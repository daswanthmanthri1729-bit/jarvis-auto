"""App control screens: keys, permissions (enforced by the brain) and chat history."""

from __future__ import annotations

import pytest

pytest.importorskip("fastapi")

from fastapi import FastAPI  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from ultron.server import control, ultron_brain  # noqa: E402


@pytest.fixture(autouse=True)
def home(monkeypatch, tmp_path):
    monkeypatch.setattr(control, "get_config_dir", lambda: tmp_path)
    monkeypatch.setattr(ultron_brain, "_history_file", lambda: tmp_path / "h.jsonl")
    from ultron.server import cloud_router

    monkeypatch.setattr(cloud_router, "_CLOUD_ENV_FILE", tmp_path / "cloud-keys.env")
    monkeypatch.delenv("ULTRON_PROVIDER", raising=False)
    monkeypatch.setattr(ultron_brain, "log_action", lambda *a, **k: None)
    return tmp_path


def _client(base: str = "http://127.0.0.1") -> TestClient:
    app = FastAPI()
    app.include_router(ultron_brain.ultron_router)
    return TestClient(app, base_url=base)


def test_keys_are_saved_shown_masked_and_used_by_the_brain_at_once(home):
    (home / "cloud-keys.env").write_text("TELEGRAM_BOT_TOKEN=keepme123\n")
    c = _client()
    r = c.post("/v1/ultron/keys", json={"name": "OPENROUTER_API_KEY", "value": "sk-or-abcdef9876"})
    assert r.status_code == 200
    r = c.post("/v1/ultron/keys", json={"provider": "openrouter"})
    state = r.json()
    assert state["provider"] == "openrouter"
    row = next(b for b in state["brains"] if b["id"] == "openrouter")
    assert row["hint"] == "…9876" and "abcdef" not in r.text  # never sent back whole
    assert "TELEGRAM_BOT_TOKEN=keepme123" in (home / "cloud-keys.env").read_text()
    url, headers, model = ultron_brain._endpoint(ultron_brain.CLOUD_MODEL)
    assert url.startswith("https://openrouter.ai/")
    assert headers["Authorization"] == "Bearer sk-or-abcdef9876"
    # removing it
    c.post("/v1/ultron/keys", json={"name": "OPENROUTER_API_KEY", "value": ""})
    assert "OPENROUTER_API_KEY" not in (home / "cloud-keys.env").read_text()


def test_bad_keys_are_refused():
    c = _client()
    assert c.post("/v1/ultron/keys", json={"name": "PATH", "value": "x" * 20}).status_code == 400
    bad = {"name": "NVIDIA_API_KEY", "value": "two words here"}
    assert c.post("/v1/ultron/keys", json=bad).status_code == 400
    nl = {"name": "NVIDIA_API_KEY", "value": "abcdefgh\nULTRON_PROVIDER=x"}
    assert c.post("/v1/ultron/keys", json=nl).status_code == 400
    assert c.post("/v1/ultron/keys", json={"provider": "evil"}).status_code == 400


def test_control_routes_refuse_other_hosts_and_pages():
    c = _client("http://evil.example")
    assert c.get("/v1/ultron/keys").status_code == 403
    r = _client().post(
        "/v1/ultron/permissions", json={"all": True}, headers={"Origin": "https://evil.example"}
    )
    assert r.status_code == 403


def test_switched_off_tools_dont_run(monkeypatch):
    from ultron.server import pc_control

    ran = []
    monkeypatch.setattr(pc_control, "run", lambda *a: ran.append(a) or "opened")
    control.set_perms({"group": "apps", "on": False})
    out = ultron_brain._run_tool_raw("t1", "open_app", {"name": "notepad"})
    assert "switched off" in out and not ran
    control.set_perms({"group": "apps", "on": True})
    assert ultron_brain._run_tool_raw("t1", "open_app", {"name": "notepad"}) == "opened"


def test_ask_first_off_runs_risky_steps_without_a_yes(monkeypatch):
    from ultron.server import assistant_tools as at

    done = []
    monkeypatch.setattr(at, "execute", lambda action, args: done.append(action) or "Shutting down.")
    out = ultron_brain._run_tool_raw("t2", "power", {"action": "shutdown"})
    assert "NOT done" in out and not done  # asks by default
    ultron_brain._DRAFTS.pop("t2", None)
    control.set_perms({"all": True})
    assert ultron_brain._run_tool_raw("t2", "power", {"action": "shutdown"}) == "Shutting down."


def test_real_money_trades_always_ask():
    control.set_perms({"all": True})
    assert not control.skip_ask("trade", "trade", {"live": True})
    assert control.skip_ask("trade", "trade", {"live": False})


def test_chats_can_be_cleared(home):
    c = _client()
    c.post("/v1/ultron/history", json={"entries": [{"id": "voice-1", "role": "user", "text": "hi"}]})
    assert len(c.get("/v1/ultron/history").json()["entries"]) == 1
    assert c.delete("/v1/ultron/history").json() == {"cleared": True}
    assert c.get("/v1/ultron/history").json()["entries"] == []


def test_phone_think_lends_the_brain_without_tools(monkeypatch):
    seen = {}
    monkeypatch.setattr(
        ultron_brain, "_chat", lambda msgs, tools: seen.update(msgs=msgs, tools=tools) or {"content": '{"do":"done"}'}
    )
    c = _client()
    r = c.post("/v1/ultron/phone/think", json={"messages": [{"role": "tool", "content": "x" * 9000}]})
    assert r.json() == {"text": '{"do":"done"}'}
    assert seen["tools"] is False and seen["msgs"][0]["role"] == "user" and len(seen["msgs"][0]["content"]) == 8000
    assert c.post("/v1/ultron/phone/think", json={"messages": []}).status_code == 400
    assert _client("http://evil.example").post("/v1/ultron/phone/think", json={"messages": [{}]}).status_code == 403
