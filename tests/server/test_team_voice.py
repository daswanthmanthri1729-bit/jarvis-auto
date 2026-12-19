"""Voice access to the team: background job, spoken summary, report file, no approvals."""

from __future__ import annotations

import sys
import time
from pathlib import Path

import pytest

pytest.importorskip("fastapi")

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "agents"))
from test_team import RoleEngine, _team_tools  # noqa: E402,F401  (fixture re-registers tools)

from ultron.server import team_voice  # noqa: E402


@pytest.fixture
def voice(monkeypatch, tmp_path):
    events: list[tuple[str, str]] = []
    sent: list[str] = []
    monkeypatch.setattr(team_voice.at, "push_event", lambda kind, text: events.append((kind, text)))
    monkeypatch.setattr(team_voice.at, "_telegram", sent.append)
    monkeypatch.setattr(team_voice, "get_config_dir", lambda: tmp_path)
    from ultron.core.config import load_config

    monkeypatch.setattr(team_voice.team, "resolve_engine", lambda: (RoleEngine(), "fake", load_config()))
    return events, sent, tmp_path


def _wait(events: list, timeout: float = 20) -> None:
    end = time.time() + timeout
    while not events and time.time() < end:
        time.sleep(0.05)
    assert events, "team job never reported back"


def test_voice_team_job_reports_by_voice_telegram_and_file(voice):
    events, sent, home = voice
    first = team_voice.run("ask_team", {"goal": "Make something about X"}, "ask the team")
    assert "on it" in first
    busy = team_voice.run("ask_team", {"goal": "another"}, "ask the team")
    assert "still on the last job" in busy or "on it" in busy  # second one may land after the first ends
    _wait(events)
    kind, spoken = events[0]
    assert kind == "team" and spoken.startswith("The team is done.")
    assert len(spoken) < 600
    report = next((home / "team-reports").glob("*.md")).read_text(encoding="utf-8")
    assert "R-ANSWER" in report and "W-ANSWER" in report
    assert sent and len(sent[0]) <= team_voice.TELEGRAM_CHARS + 200


def test_risky_member_asks_first_and_starts_nothing(voice):
    events, _, _ = voice
    out = team_voice.run("ask_team", {"goal": "add a cube", "member": "blender_engineer"}, "ask the blender engineer")
    assert isinstance(out, dict) and out["action"] == "ask_team"
    assert "Say yes" in out["confirm"]
    assert out["args"] == {"goal": "add a cube", "member": "blender_engineer"}
    time.sleep(0.3)
    assert not events  # nothing ran before the yes


def test_yes_starts_that_member(voice):
    events, _, _ = voice
    out = team_voice.execute("ask_team", {"goal": "add a cube", "member": "blender_engineer"})
    assert "on it" in out
    _wait(events)
    assert "did not start" not in events[0][1] and "OTHER" in events[0][1]


def test_execute_rejects_anything_but_a_risky_member():
    assert "Unknown action" in team_voice.execute("ask_team", {"goal": "x", "member": "researcher"})
    assert "Unknown action" in team_voice.execute("ask_team", {"goal": "", "member": "blender_engineer"})
    assert "Unknown action" in team_voice.execute("other", {"goal": "x", "member": "blender_engineer"})


def test_approver_only_says_yes_to_the_approved_start():
    q = team_voice.team.start_question("Blender Engineer", "add a cube")
    ask = team_voice._approver(q)
    assert ask(q) is True
    assert ask("Allow execution of tool 'shell_exec' with args {'command': 'del *'}?") is False
    assert ask(team_voice.team.start_question("Software Engineer", "add a cube")) is False
    assert team_voice._approver(None)(q) is False  # the Chief's runs approve nothing


def test_chief_by_voice_refuses_risky_members(voice):
    events, _, _ = voice
    team_voice._start("add a cube", "blender_engineer", None)  # as if the Chief had picked it
    _wait(events)
    assert "did not start" in events[0][1]


def test_engineer_by_voice_works_in_its_own_folder(voice, monkeypatch, tmp_path):
    events, _, _ = voice
    seen = {}
    monkeypatch.setattr(team_voice, "WORKSPACE", tmp_path / "UltronWorkspace")
    monkeypatch.setattr(team_voice.team, "run_agent", lambda *a, **kw: seen.update(kw) or "done")
    team_voice.execute("ask_team", {"goal": "make a todo app", "member": "software_engineer"})
    _wait(events)
    assert seen["workspace"] == str(tmp_path / "UltronWorkspace")
    assert (tmp_path / "UltronWorkspace").is_dir()


def test_voice_input_checks(voice):
    assert "What should" in team_voice.run("ask_team", {"goal": " "}, "")
    assert "no team member" in team_voice.run("ask_team", {"goal": "x", "member": "cfo"}, "")


def test_summary_is_short_and_cut_at_a_sentence():
    long = "First fact here. " * 60
    s = team_voice.summary(long, Path("r.md"))
    assert len(s) < team_voice.SPOKEN_CHARS + 120 and s.endswith("is in r.md.")
    assert "First fact here." in s


def test_brain_runs_the_held_team_action_only_on_yes(monkeypatch):
    from ultron.server import ultron_brain

    calls = []
    monkeypatch.setattr(team_voice, "execute", lambda action, args: calls.append((action, args)) or "started")
    monkeypatch.setattr(ultron_brain, "log_action", lambda *a, **k: None)
    draft = {"kind": "pc", "mod": team_voice.__name__, "say": "Say yes to let it start, or cancel.",
             "action": "ask_team", "args": {"goal": "add a cube", "member": "blender_engineer"}}
    assert ultron_brain._approved("c1", draft, "no") == "Okay, cancelled."
    assert not calls
    assert ultron_brain._approved("c1", draft, "yes") == "started"
    assert calls == [("ask_team", {"goal": "add a cube", "member": "blender_engineer"})]


def test_voice_startup_runs_the_board_and_gives_the_standup(voice, monkeypatch):
    events, sent, home = voice
    from ultron.agents import startup

    monkeypatch.setattr(startup, "get_config_dir", lambda: home)
    monkeypatch.setattr(team_voice.team, "run_agent", lambda member, prompt, **kw: f"{member} report")
    assert "no startup yet" in team_voice.run("startup", {"action": "status"}, "how's the startup")
    assert "What's the startup idea" in team_voice.run("startup", {"action": "start"}, "start a startup")
    said = team_voice.run("startup", {"action": "start", "idea": "Fridge meal plans"}, "start a startup")
    assert "Startup started" in said
    end = time.time() + 20
    while not any("standup" in t for _, t in events) and time.time() < end:
        time.sleep(0.05)
    assert [k for k, _ in events] == ["startup"] * (len(startup.PLAYBOOK) + 1)
    assert "Your next step: Build the MVP" in events[-1][1] and sent
    done = team_voice.run("startup", {"action": "done"}, "I published the landing page")
    assert done.startswith("Ticked off: Publish the landing page")
