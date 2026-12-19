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


def test_voice_never_approves(voice):
    events, _, _ = voice
    team_voice.run("ask_team", {"goal": "add a cube", "member": "blender_engineer"}, "ask the blender engineer")
    _wait(events)
    assert "did not start" in events[0][1]


def test_voice_input_checks(voice):
    assert "What should" in team_voice.run("ask_team", {"goal": " "}, "")
    assert "no team member" in team_voice.run("ask_team", {"goal": "x", "member": "cfo"}, "")


def test_summary_is_short_and_cut_at_a_sentence():
    long = "First fact here. " * 60
    s = team_voice.summary(long, Path("r.md"))
    assert len(s) < team_voice.SPOKEN_CHARS + 120 and s.endswith("is in r.md.")
    assert "First fact here." in s
