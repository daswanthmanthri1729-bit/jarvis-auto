"""Voice access to Ultron's core team: "Ultron, ask the team to ...".

The team works for minutes, so it runs in the background. When it is done,
Ultron says a short summary, sends the report to Telegram and saves the full
report in ~/.openjarvis/team-reports/.

Approvals by voice: the brain takes one spoken yes right before an action.
- Name the Software Engineer or Blender Engineer and Ultron asks first; your
  yes lets that one member start. Nothing else is approved by it.
- Every other question that comes up mid-run is answered no: shell commands
  (the Video Editor's), and risky members the Chief of Staff tries to use.
  The report says so; for those, use `ultron team` in a terminal.
- By voice the Software Engineer works in ~/UltronWorkspace, never in
  Ultron's own code (changing Ultron is the owner-only self_dev action).
"""

from __future__ import annotations

import logging
import threading
import time
from pathlib import Path
from typing import Any

from ultron.agents import startup, team
from ultron.core.paths import get_config_dir
from ultron.server import assistant_tools as at

logger = logging.getLogger(__name__)

TOOLS = [
    at._fn(
        "ask_team",
        "Give a bigger goal to Ultron's team (a Chief of Staff with research, writing, business, "
        "trading analysis, security review and AI research lab members). Runs in the background "
        "for minutes; the report comes back by voice and Telegram. Use it when the user asks the "
        "team, or for multi-step research, writing or analysis work.",
        {
            "goal": {"type": "string", "description": "The goal in the user's words, with every detail they gave."},
            "member": {
                "type": "string",
                "enum": sorted(team.members()),
                "description": "Only when the user names one team member.",
            },
        },
        ["goal"],
    ),
    at._fn(
        "startup",
        "Startup mode: the team works on a startup idea like a founding team (research, product "
        "spec, design, launch plan, money, pitch) on a task board. start: begin a new startup with "
        "the idea. status: the standup, how the startup is going. done: the user finished one of "
        "their own steps (built the MVP, published, sent outreach, talked to customers).",
        {
            "action": {"type": "string", "enum": ["start", "status", "done"]},
            "idea": {"type": "string", "description": "For start: the idea in the user's words."},
        },
        ["action"],
    ),
]
NAMES = {t["function"]["name"] for t in TOOLS}

_JOB = threading.Lock()  # one team job at a time
SPOKEN_CHARS = 400
TELEGRAM_CHARS = 3800  # Telegram's limit is 4096
WORKSPACE = Path.home() / "UltronWorkspace"


def _approver(approved: str | None):
    """Yes only to the exact start question the owner already said yes to."""

    def ask(question: str) -> bool:
        ok = approved is not None and question == approved
        logger.info("Team approval by voice %s: %s", "given" if ok else "refused", question[:200])
        return ok

    return ask


def _save(goal: str, report: str) -> Path:
    folder = get_config_dir() / "team-reports"
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / time.strftime("%Y-%m-%d_%H%M%S.md")
    path.write_text(f"# {goal}\n\n{report}\n", encoding="utf-8")
    return path


def summary(report: str, path: Path) -> str:
    """Short enough to speak: the first paragraph, cut at a sentence if it is long."""
    first = report.strip().split("\n\n", 1)[0].strip()
    if len(first) > SPOKEN_CHARS:
        cut = first[:SPOKEN_CHARS]
        first = cut[: cut.rfind(". ") + 1] or cut + "..."
    return f"The team is done. {first} The full report is in {path.name}."


def _work(goal: str, member: str, approved: str | None) -> None:
    try:
        engine, model, config = team.resolve_engine()
        WORKSPACE.mkdir(exist_ok=True)
        report = team.run_agent(
            member, goal, engine=engine, model=model, config=config,
            ask=_approver(approved), workspace=str(WORKSPACE),
        )
        path = _save(goal, report)
        spoken = summary(report, path)
        text = f"Team report: {goal}\n\n{report}"
        if len(text) > TELEGRAM_CHARS:
            text = text[:TELEGRAM_CHARS] + f"\n\n(cut short; full report: {path})"
    except Exception as exc:  # report it; never crash the server thread
        logger.warning("Team job failed: %s", exc)
        spoken = text = f"The team couldn't finish: {exc}"
    finally:
        _JOB.release()
    at.push_event("team", spoken)
    at._telegram(text)


def _startup_work(board: dict) -> None:
    try:
        engine, model, config = team.resolve_engine()
        ask = _approver(None)  # members that need a yes don't run from here
        startup.run_team(
            board,
            lambda member, prompt: team.run_agent(member, prompt, engine=engine, model=model, config=config, ask=ask),
            lambda t: at.push_event("startup", f"{t['title']} is done."),
        )
        spoken = startup.standup(board)
    except Exception as exc:  # report it; never crash the server thread
        logger.warning("Startup job failed: %s", exc)
        spoken = f"The startup team couldn't finish: {exc}"
    finally:
        _JOB.release()
    at.push_event("startup", spoken)
    at._telegram(f"{spoken}\n\nReports: {board['folder']}")


def _startup(args: dict[str, Any], said: str) -> str:
    action = str(args.get("action") or "status")
    if action == "status":
        return startup.standup()
    board = startup.load()
    if action == "done":
        if board is None:
            return startup.standup()
        step = startup.tick(board, said)
        return f"Ticked off: {step['title'].split(':')[0]}. " + startup.standup(board) if step else (
            "Which of your steps did you finish? " + startup.standup(board)
        )
    idea = str(args.get("idea") or "").strip()
    if not idea:
        return "What's the startup idea?"
    if not _JOB.acquire(blocking=False):
        return "The team is still on the last job. I'll tell you when it's done."
    try:
        board = startup.start(idea)
    except Exception:
        _JOB.release()
        raise
    threading.Thread(target=_startup_work, args=(board,), daemon=True, name="startup-job").start()
    return (
        "Startup started. The team does research, the product spec, design, the launch plan, "
        "the money and the pitch, in that order. I'll tell you as each one is done."
    )


def run(name: str, args: dict[str, Any], said: str) -> Any:
    if name == "startup":
        return _startup(args, said)
    goal = str(args.get("goal") or "").strip()
    if not goal:
        return "What should the team work on?"
    member = str(args.get("member") or "") or team.CHIEF
    if member != team.CHIEF and member not in team.members():
        return f"There's no team member called {member}."
    tpl = team.members().get(member, {})
    if tpl.get("approval"):
        name = tpl.get("name", member)
        where = f" in your {WORKSPACE.name} folder" if tpl.get("agent_type") == "openhands" else " in your open Blender"
        return {
            "confirm": f"The {name} works on its own{where} and doesn't ask again once it starts. "
            f"Say yes to let it start, or cancel.",
            "action": "ask_team",
            "args": {"goal": goal, "member": member},
        }
    return _start(goal, member, None)


def _start(goal: str, member: str, approved: str | None) -> str:
    if not _JOB.acquire(blocking=False):
        return "The team is still on the last job. I'll tell you when it's done."
    threading.Thread(target=_work, args=(goal, member, approved), daemon=True, name="team-job").start()
    who = "The team is" if member == team.CHIEF else f"The {team.members()[member].get('name', member)} is"
    return f"{who} on it. It can take a few minutes; I'll tell you when it's done."


def execute(action: str, args: dict[str, Any]) -> str:
    """Runs only after the owner's spoken yes to the confirm from run()."""
    goal = str(args.get("goal") or "").strip()
    tpl = team.members().get(str(args.get("member") or ""))
    if action != "ask_team" or not goal or not tpl or not tpl.get("approval"):
        return f"Unknown action {action}"
    member = tpl["id"]
    return _start(goal, member, team.start_question(tpl.get("name", member), goal))
