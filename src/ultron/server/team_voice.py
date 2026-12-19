"""Voice access to Ultron's core team: "Ultron, ask the team to ...".

The team works for minutes, so it runs in the background. When it is done,
Ultron says a short summary, sends the report to Telegram and saves the full
report in ~/.openjarvis/team-reports/.

By voice, every approval the team asks for mid-run is answered no: the brain
can only take one yes right before an action, not questions that come up
later. So the Software Engineer and Blender Engineer don't start and shell
commands are refused; the report says so. For those, use `ultron team` in a
terminal, where you can answer each question.
"""

from __future__ import annotations

import logging
import threading
import time
from pathlib import Path
from typing import Any

from ultron.agents import team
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
    )
]
NAMES = {t["function"]["name"] for t in TOOLS}

_JOB = threading.Lock()  # one team job at a time
SPOKEN_CHARS = 400
TELEGRAM_CHARS = 3800  # Telegram's limit is 4096
_NO_TERMINAL = "nobody to ask by voice"


def _deny(question: str) -> bool:
    logger.info("Team approval refused by voice (%s): %s", _NO_TERMINAL, question[:200])
    return False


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


def _work(goal: str, member: str) -> None:
    try:
        engine, model, config = team.resolve_engine()
        report = team.run_agent(member, goal, engine=engine, model=model, config=config, ask=_deny)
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


def run(name: str, args: dict[str, Any], said: str) -> Any:
    goal = str(args.get("goal") or "").strip()
    if not goal:
        return "What should the team work on?"
    member = str(args.get("member") or "") or team.CHIEF
    if member != team.CHIEF and member not in team.members():
        return f"There's no team member called {member}."
    if not _JOB.acquire(blocking=False):
        return "The team is still on the last job. I'll tell you when it's done."
    threading.Thread(target=_work, args=(goal, member), daemon=True, name="team-job").start()
    who = "The team is" if member == team.CHIEF else f"The {team.members()[member].get('name', member)} is"
    return f"{who} on it. It can take a few minutes; I'll tell you when it's done."


def execute(action: str, args: dict[str, Any]) -> str:
    return f"Unknown action {action}"  # nothing here needs a yes before it starts
