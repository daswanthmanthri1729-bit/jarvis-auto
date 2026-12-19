"""Calls, texts and WhatsApp: contacts, number checks and the spoken yes."""

from __future__ import annotations

import pytest

pytest.importorskip("fastapi")

from ultron.server import control, phone_tools, ultron_brain  # noqa: E402


@pytest.fixture(autouse=True)
def home(monkeypatch, tmp_path):
    monkeypatch.setattr(phone_tools, "get_config_dir", lambda: tmp_path)
    monkeypatch.setattr(control, "get_config_dir", lambda: tmp_path)
    monkeypatch.setattr(ultron_brain, "log_action", lambda *a, **k: None)


def test_numbers_are_normalized():
    assert phone_tools.normalize("98765 43210") == "+919876543210"
    assert phone_tools.normalize("+1 (415) 555-0100") == "+14155550100"
    assert phone_tools.normalize("0044 20 7946 0958") == "+442079460958"
    assert phone_tools.normalize("123") == ""


def test_contacts_are_saved_and_found_by_name():
    phone_tools.run("save_contact", {"name": "Mom", "number": "9876543210"})
    phone_tools.run("save_contact", {"name": "Ravi Kumar", "number": "+91 91234 56789"})
    assert phone_tools.resolve("mom") == ("Mom", "+919876543210")
    assert phone_tools.resolve("Ravi") == ("Ravi Kumar", "+919123456789")
    assert "don't have a number" in phone_tools.resolve("Priya")


def test_message_needs_a_yes_even_with_ask_first_off(monkeypatch):
    phone_tools.run("save_contact", {"name": "Mom", "number": "9876543210"})
    control.set_perms({"all": True})  # "allow everything, don't ask"
    sent = []
    monkeypatch.setattr(phone_tools, "execute", lambda a, args: sent.append((a, args)) or "Sent on WhatsApp.")
    said = "whatsapp mom I'll be late"
    out = ultron_brain._run_tool_raw("p1", "send_whatsapp", {"to": "mom", "message": "I'll be late"}, said)
    assert "NOT done" in out and not sent
    draft = ultron_brain._DRAFTS.pop("p1")
    assert "Mom (+919876543210)" in draft["say"] and "I'll be late" in draft["say"]
    assert ultron_brain._approved("p1", draft, "yes") == "Sent on WhatsApp."
    assert sent == [("send_whatsapp", {"number": "+919876543210", "message": "I'll be late"})]


def test_only_when_the_user_asked():
    out = phone_tools.run("phone_call", {"to": "9876543210"}, "what's the weather")
    assert "own words" in out


def test_switched_off_in_permissions():
    control.set_perms({"group": "phone", "on": False})
    out = ultron_brain._run_tool_raw("p2", "phone_call", {"to": "9876543210"}, "call 9876543210")
    assert "switched off" in out


def test_links():
    assert phone_tools.link("phone_call", "+919876543210", "") == "tel:+919876543210"
    assert phone_tools.link("send_text", "+919876543210", "hi") == "sms:+919876543210?body=hi"


def test_incoming_message_says_kind_and_sender_only(monkeypatch):
    from fastapi import FastAPI
    from fastapi.testclient import TestClient

    from ultron.server import assistant_tools

    said = []
    monkeypatch.setattr(assistant_tools, "push_event", lambda kind, text: said.append(text))
    app = FastAPI()
    app.include_router(ultron_brain.ultron_router)
    c = TestClient(app, base_url="http://127.0.0.1")
    r = c.post("/v1/ultron/notify", json={"kind": "whatsapp", "from": "Mom", "text": "secret"})
    assert r.json() == {"spoken": True}
    assert said == ["Sir, a WhatsApp message from Mom."]
    assert c.post("/v1/ultron/notify", json={"kind": "email", "from": "x"}).json() == {"spoken": False}
    remote = TestClient(app, base_url="http://evil.example")
    assert remote.post("/v1/ultron/notify", json={"kind": "sms", "from": "x"}).status_code == 403
