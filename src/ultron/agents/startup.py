"""Startup mode: the team works on one startup idea like a small founding team.

A startup is a folder in ~/.openjarvis/startup/ with a task board (board.json)
and one report per finished task. The team runs a fixed founder playbook in
order, each member reading the work before it:
research -> product spec -> design -> launch plan -> money -> pitch.

The team only researches and writes. Steps that act in the world (building the
MVP, publishing, sending outreach) are the owner's steps on the same board; the
owner ticks them off ("Ultron, the startup: I sent the outreach").
"""

from __future__ import annotations

import json
import re
import time
from pathlib import Path
from typing import Any, Callable, Dict, Optional

from ultron.core.paths import get_config_dir

PLAYBOOK = [
    ("researcher", "Market research", "The problem, who has it, how big the market is, and the top 5 competitors with their prices."),
    ("product_manager", "Product spec", "Target users, the MVP's 3 to 5 features, what is out of scope, and a short roadmap."),
    ("designer", "Design", "The MVP's screens and user flow, and a landing page draft saved as landing.html in the startup folder."),
    ("growth_sales", "Launch plan", "The first customers, 2 or 3 channels, a 30-day launch plan, outreach drafts and a pricing idea."),
    ("finance_cfo", "Money", "Costs, a pricing check, break-even and a 12-month forecast."),
    ("business_analyst", "Pitch", "A one-page pitch and a 10-slide deck outline, using all the work above."),
]
OWNER_STEPS = [
    "Build the MVP: say, ask the software engineer to build the MVP from the spec",
    "Publish the landing page",
    "Send the outreach drafts to your first customers",
    "Talk to 10 possible customers and tell the team what they said",
]
CONTEXT_CHARS = 3000  # per earlier report, so the prompt stays small


def root() -> Path:
    return get_config_dir() / "startup"


def current() -> Optional[Path]:
    """The newest startup folder (folders start with their start time)."""
    folders = sorted(p for p in root().glob("*/board.json")) if root().is_dir() else []
    return folders[-1].parent if folders else None


def load(folder: Optional[Path] = None) -> Optional[Dict[str, Any]]:
    folder = folder or current()
    if folder is None:
        return None
    board = json.loads((folder / "board.json").read_text(encoding="utf-8"))
    board["folder"] = str(folder)
    return board


def save(board: Dict[str, Any]) -> None:
    data = {k: v for k, v in board.items() if k != "folder"}
    Path(board["folder"], "board.json").write_text(json.dumps(data, indent=2), encoding="utf-8")


def start(idea: str) -> Dict[str, Any]:
    idea = idea.strip()
    if not idea:
        raise ValueError("Say the startup idea.")
    slug = "-".join(re.findall(r"[a-z0-9]+", idea.lower())[:5]) or "startup"
    folder = root() / f"{time.strftime('%Y-%m-%d_%H%M%S')}_{slug}"
    folder.mkdir(parents=True)
    board = {
        "idea": idea,
        "started": time.strftime("%Y-%m-%d %H:%M"),
        "tasks": [
            {"id": i + 1, "member": m, "title": t, "brief": b, "status": "todo", "report": ""}
            for i, (m, t, b) in enumerate(PLAYBOOK)
        ]
        + [
            {"id": len(PLAYBOOK) + i + 1, "member": "owner", "title": s, "brief": "", "status": "todo", "report": ""}
            for i, s in enumerate(OWNER_STEPS)
        ],
        "folder": str(folder),
    }
    save(board)
    return board


def task_prompt(board: Dict[str, Any], task: Dict[str, Any]) -> str:
    parts = [f"Startup idea: {board['idea']}", f"Your task: {task['title']}. {task['brief']}"]
    for done in board["tasks"]:
        if done["status"] == "done" and done["report"]:
            text = Path(board["folder"], done["report"]).read_text(encoding="utf-8")
            parts.append(f"## Earlier work: {done['title']}\n{text[:CONTEXT_CHARS]}")
    parts.append(f"Save files in this folder: {board['folder']}")
    return "\n\n".join(parts)


def run_team(
    board: Dict[str, Any],
    run: Callable[[str, str], str],
    on_done: Callable[[Dict[str, Any]], None] = lambda t: None,
) -> Dict[str, Any]:
    """Run every open team task in order. *run(member, prompt)* returns the report."""
    for task in board["tasks"]:
        if task["member"] == "owner" or task["status"] == "done":
            continue
        task["status"] = "doing"
        save(board)
        report = run(task["member"], task_prompt(board, task))
        name = f"{task['id']:02d}-{task['member']}.md"
        Path(board["folder"], name).write_text(f"# {task['title']}\n\n{report}\n", encoding="utf-8")
        task.update(status="done", report=name)
        save(board)
        on_done(task)
    return board


def tick(board: Dict[str, Any], said: str) -> Optional[Dict[str, Any]]:
    """Mark the owner step that shares the most words with *said* as done."""
    words = set(re.findall(r"[a-z]{3,}", said.lower()))
    open_steps = [t for t in board["tasks"] if t["member"] == "owner" and t["status"] != "done"]
    scored = [(len(words & set(re.findall(r"[a-z]{3,}", t["title"].lower()))), t) for t in open_steps]
    best = max(scored, key=lambda s: s[0], default=(0, None))
    if best[0] < 2:  # one shared word is too weak a match
        return None
    best[1]["status"] = "done"
    save(board)
    return best[1]


def standup(board: Optional[Dict[str, Any]] = None) -> str:
    board = board or load()
    if board is None:
        return "There's no startup yet. Say: start a startup, and the idea."
    tasks = board["tasks"]
    done = [t["title"] for t in tasks if t["status"] == "done" and t["member"] != "owner"]
    doing = [t["title"] for t in tasks if t["status"] == "doing"]
    team_next = [t["title"] for t in tasks if t["status"] == "todo" and t["member"] != "owner"]
    yours = [t["title"].split(":")[0] for t in tasks if t["member"] == "owner" and t["status"] != "done"]
    out = [f"Startup standup for {board['idea']}."]
    if done:
        out.append(f"Done: {', '.join(done)}.")
    if doing:
        out.append(f"Working on: {', '.join(doing)}.")
    if team_next:
        out.append(f"Next for the team: {team_next[0]}.")
    if yours and not team_next and not doing:
        out.append(f"Your next step: {yours[0]}. {len(yours) - 1} more after that." if len(yours) > 1 else f"Your last step: {yours[0]}.")
    if not team_next and not doing and not yours:
        out.append("Every step on the board is done.")
    return " ".join(out)

