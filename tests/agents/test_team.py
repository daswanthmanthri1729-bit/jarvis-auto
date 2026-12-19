"""Ultron's core team: delegation, parallel members and enforced approvals."""

from __future__ import annotations

import json
import threading
from typing import Any

import pytest

from ultron.agents import team
from ultron.engine._stubs import InferenceEngine


@pytest.fixture(autouse=True)
def _team_tools():
    """conftest empties the tool registry before each test; put back what the team uses."""
    import ultron.tools as pkg
    from ultron.core.registry import ToolRegistry
    from ultron.tools._stubs import BaseTool

    for mod_name in pkg._BUILTIN_TOOL_MODULES:
        mod = getattr(pkg, mod_name, None)
        for obj in vars(mod).values() if mod else ():
            tid = getattr(obj, "tool_id", "")
            if isinstance(obj, type) and issubclass(obj, BaseTool) and tid and not ToolRegistry.contains(tid):
                ToolRegistry.register_value(tid, obj)


def _call(name: str, args: dict) -> dict:
    return {"id": f"c-{name}", "name": name, "arguments": json.dumps(args)}


class RoleEngine(InferenceEngine):
    """Answers by role (read from the system prompt), so parallel members work."""

    engine_id = "role-fake"

    def __init__(self) -> None:
        self.lock = threading.Lock()
        self.seen: list[tuple[str, list]] = []

    def generate(self, messages: list, *, model: str, **kw: Any) -> dict:
        text = "\n".join(str(getattr(m, "content", "")) for m in messages)
        tool_said = [str(getattr(m, "content", "")) for m in messages if str(getattr(m, "role", "")).lower().endswith("tool")]
        if "Chief of Staff" in text:
            role = "chief"
        elif "Research Analyst" in text:
            role = "researcher"
        elif "Content Writer" in text:
            role = "writer"
        elif "Video Editor" in text:
            role = "video"
        else:
            role = "other"
        with self.lock:
            self.seen.append((role, tool_said))
        out: dict[str, Any] = {"content": "", "model": model, "usage": {"prompt_tokens": 1, "completion_tokens": 1, "total_tokens": 2}}
        if role == "chief" and not tool_said:
            out["tool_calls"] = [_call("delegate", {"assignments": [
                {"agent": "researcher", "task": "Find 3 facts about X"},
                {"agent": "content_writer", "task": "Write a tagline about X"},
            ]})]
        elif role == "chief":
            out["content"] = "REPORT: " + tool_said[-1]
        elif role == "video" and not tool_said:
            out["tool_calls"] = [_call("shell_exec", {"command": "ffmpeg -version"})]
        elif role == "video":
            out["content"] = "VIDEO: " + tool_said[-1]
        else:
            out["content"] = {"researcher": "R-ANSWER", "writer": "W-ANSWER"}.get(role, "OTHER")
        out["finish_reason"] = "tool_calls" if out.get("tool_calls") else "stop"
        return out

    async def stream(self, messages, *, model, **kw):  # pragma: no cover - unused
        yield self.generate(messages, model=model)["content"]

    def list_models(self) -> list[str]:
        return ["fake"]

    def health(self) -> bool:
        return True


def test_team_roster_has_core_members():
    m = team.members()
    assert {"researcher", "software_engineer", "research_lab", "trading_analyst"} <= set(m)
    assert team.CHIEF not in m  # the chief can't be delegated to
    for tpl in m.values():
        assert "delegate" not in tpl.get("tools", [])


def test_chief_delegates_in_parallel_and_reports():
    eng = RoleEngine()
    answer = team.run_agent(team.CHIEF, "Make something about X", engine=eng, model="fake", ask=lambda q: False)
    assert "R-ANSWER" in answer and "W-ANSWER" in answer
    assert answer.startswith("REPORT:")
    assert {"researcher", "writer"} <= {role for role, _ in eng.seen}


def test_approval_member_does_not_start_without_yes():
    asked: list[str] = []
    out = team.run_agent("blender_engineer", "add a cube", engine=RoleEngine(), model="fake", ask=lambda q: asked.append(q) or False)
    assert "did not start" in out
    assert asked and "add a cube" in asked[0]


def test_shell_command_blocked_without_yes():
    asked: list[str] = []
    out = team.run_agent("video_editor", "check ffmpeg", engine=RoleEngine(), model="fake", ask=lambda q: asked.append(q) or False)
    assert any("shell_exec" in q for q in asked)
    assert "denied" in out.lower()


def test_unknown_member_is_refused():
    out = team.run_agent("cfo", "x", engine=RoleEngine(), model="fake")
    assert "no team member" in out.lower()


def test_delegate_tool_refuses_outside_the_chief():
    from ultron.tools.team_tools import DelegateTool

    r = DelegateTool().execute(assignments=[{"agent": "researcher", "task": "x"}])
    assert not r.success and "Chief of Staff" in r.content


def test_no_terminal_means_no(monkeypatch):
    import io
    import sys

    monkeypatch.setattr(sys, "stdin", io.StringIO(""))
    assert team.ask_terminal("ok?") is False
