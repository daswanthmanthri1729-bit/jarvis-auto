"""Startup mode: the board, the playbook order, owner steps, the standup and member skills."""

from __future__ import annotations

import time
from pathlib import Path

import pytest

from ultron.agents import startup, team


@pytest.fixture
def home(monkeypatch, tmp_path):
    monkeypatch.setattr(startup, "get_config_dir", lambda: tmp_path)
    return tmp_path


def test_team_runs_the_playbook_in_order_and_each_reads_the_work_before(home):
    board = startup.start("Meal plans from what is in the fridge")
    seen: list[tuple[str, str]] = []
    startup.run_team(board, lambda m, p: seen.append((m, p)) or f"{m.upper()}-REPORT")
    assert [m for m, _ in seen] == [m for m, _, _ in startup.PLAYBOOK]
    assert "RESEARCHER-REPORT" in seen[1][1] and "fridge" in seen[1][1]
    assert "PRODUCT_MANAGER-REPORT" in seen[-1][1]
    saved = startup.load()
    assert all(t["status"] == "done" for t in saved["tasks"] if t["member"] != "owner")
    assert (Path(saved["folder"]) / "01-researcher.md").read_text(encoding="utf-8").startswith("# Market research")


def test_rerun_skips_finished_tasks(home):
    board = startup.start("idea")
    calls: list[str] = []
    startup.run_team(board, lambda m, p: calls.append(m) or "ok")
    startup.run_team(startup.load(), lambda m, p: calls.append(m) or "ok")
    assert len(calls) == len(startup.PLAYBOOK)


def test_standup_and_owner_ticks(home):
    assert "no startup yet" in startup.standup()
    board = startup.start("A dog walking app")
    assert "Next for the team: Market research" in startup.standup()
    startup.run_team(board, lambda m, p: "ok")
    text = startup.standup()
    assert "Done: Market research" in text and "Your next step: Build the MVP" in text
    assert startup.tick(board, "I did it") is None  # too vague to match a step
    step = startup.tick(board, "I sent the outreach drafts")
    assert step and step["title"].startswith("Send the outreach")
    for t in board["tasks"]:
        t["status"] = "done"
    assert "Every step on the board is done" in startup.standup(board)


def test_newest_startup_is_current(home):
    startup.start("first idea")
    time.sleep(1.1)  # folder names carry the start second
    startup.start("second idea")
    assert startup.load()["idea"] == "second idea"


def test_new_roles_are_on_the_team_with_skills():
    members = team.members()
    for role in ("product_manager", "designer", "growth_sales", "finance_cfo"):
        assert role in members and members[role].get("skills")
        assert "{" not in members[role]["system_prompt_template"]


def test_member_gets_only_its_installed_skills(tmp_path):
    from ultron.core.config import load_config

    for name in ("write-spec", "pricing"):
        d = tmp_path / "skills" / "github" / name
        d.mkdir(parents=True)
        (d / "SKILL.md").write_text(f"---\nname: {name}\ndescription: {name} help\n---\nDo {name}.\n", encoding="utf-8")
    config = load_config()
    config.skills.skills_dir = str(tmp_path / "skills")
    got = {t.spec.name for t in team._skill_tools(["write-spec", "not-installed"], [], config)}
    assert got == {"skill_write-spec"}
