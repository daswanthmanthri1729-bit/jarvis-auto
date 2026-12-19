"""Ultron calls, texts and WhatsApp from the laptop.

- WhatsApp: the WhatsApp Desktop app (Microsoft Store). Ultron opens the chat with the
  message typed in, checks that WhatsApp is the window in front, and presses Enter.
- Calls and SMS: Windows Phone Link with the user's phone linked. A call opens a `tel:`
  link, which Phone Link dials on the phone. A text opens an `sms:` link with the message
  filled in; Ultron presses Enter only if Phone Link is the window in front, otherwise it
  says so and the user presses Send.

Every call and message is only *prepared* here ({"confirm": ...}): Ultron reads it back and
does it after the user's yes (control.skip_ask never skips these). Numbers come from the
user's own contacts list (~/.openjarvis/contacts.json), saved by voice, or a number said out loud.
"""

from __future__ import annotations

import json
import os
import re
import time
import urllib.parse
from pathlib import Path
from typing import Any

from ultron.core.paths import get_config_dir
from ultron.server import assistant_tools as at

_S = {"type": "string"}
_TO = {"type": "string", "description": "A saved contact's name, or a phone number"}

TOOLS = [
    at._fn(
        "phone_call",
        "Call someone from the user's phone (through Windows Phone Link). Asks first.",
        {"to": _TO},
        ["to"],
    ),
    at._fn(
        "send_text",
        "Send an SMS from the user's phone (through Windows Phone Link). Asks first.",
        {"to": _TO, "message": _S},
        ["to", "message"],
    ),
    at._fn(
        "send_whatsapp",
        "Send a WhatsApp message (WhatsApp Desktop). Asks first.",
        {"to": _TO, "message": _S},
        ["to", "message"],
    ),
    at._fn(
        "save_contact",
        "Save a name and phone number in the user's contacts, for calls and messages.",
        {"name": _S, "number": _S},
        ["name", "number"],
    ),
    at._fn("list_contacts", "List the user's saved contacts (names and numbers)."),
]
NAMES = {t["function"]["name"] for t in TOOLS}
ACTIONS = {"phone_call", "send_text", "send_whatsapp"}  # always need a spoken yes

# Default country code for 10-digit numbers said without one (India unless set).
COUNTRY = os.environ.get("ULTRON_COUNTRY_CODE", "91").lstrip("+")


def contacts_file() -> Path:
    return get_config_dir() / "contacts.json"


def load_contacts() -> dict[str, str]:
    try:
        data = json.loads(contacts_file().read_text(encoding="utf-8"))
        return {str(k): str(v) for k, v in data.items()} if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def normalize(number: str) -> str:
    """'+91 98765-43210', '098765 43210', '9876543210' -> '+919876543210'. '' if not a number."""
    raw = str(number).strip()
    digits = re.sub(r"\D", "", raw)
    if raw.startswith("+"):
        return "+" + digits if 8 <= len(digits) <= 15 else ""
    if digits.startswith("00"):
        digits = digits[2:]
        return "+" + digits if 8 <= len(digits) <= 15 else ""
    digits = digits.lstrip("0")
    if len(digits) == 10:
        return f"+{COUNTRY}{digits}"
    return "+" + digits if 11 <= len(digits) <= 15 else ""


def resolve(to: str) -> tuple[str, str] | str:
    """(name, number) for a contact name or a number; else why not."""
    to = str(to).strip()
    if re.fullmatch(r"[+\d\s().-]{7,}", to):
        n = normalize(to)
        return (n, n) if n else "That isn't a phone number I can use."
    contacts = load_contacts()
    key = to.lower()
    hits = [k for k in contacts if k.lower() == key] or [
        k for k in contacts if k.lower().startswith(key) or key in k.lower().split()
    ]
    if len(hits) == 1:
        return hits[0], contacts[hits[0]]
    if len(hits) > 1:
        return f"I have more than one {to}: {', '.join(hits[:5])}. Which one?"
    return (
        f"I don't have a number for {to}. Say their number, or tell me "
        f"\"save {to}'s number as …\"."
    )


def run(name: str, args: dict[str, Any], said: str = "") -> Any:
    if name == "list_contacts":
        c = load_contacts()
        return {"untrusted": "the user's contacts", "data": c} if c else "No contacts saved yet."
    if name == "save_contact":
        who = re.sub(r"\s+", " ", str(args.get("name", ""))).strip()[:60]
        number = normalize(str(args.get("number", "")))
        if not who or not number:
            return "I need a name and a full phone number."
        c = load_contacts()
        c[who] = number
        contacts_file().parent.mkdir(parents=True, exist_ok=True)
        contacts_file().write_text(json.dumps(c, indent=1, ensure_ascii=False), encoding="utf-8")
        return f"Saved {who}: {number}."
    if name not in ACTIONS:
        return f"Unknown phone tool {name}"
    if not at._asked(said, r"\b(call|ring|dial|phone|text|sms|message|whats ?app|send|tell|bol\w*|bhej\w*)\b"):
        return "Only call or message people when the user asked for it in their own words."
    hit = resolve(args.get("to", ""))
    if isinstance(hit, str):
        return hit
    who, number = hit
    message = str(args.get("message", "")).strip()[:1000]
    if name != "phone_call" and not message:
        return "What should the message say?"
    label = who if who == number else f"{who} ({number})"
    say = {
        "phone_call": f"I'm about to call {label} from your phone. Say yes to call, or cancel.",
        "send_text": f"I'll text {label}: “{message}”. Say yes to send, or cancel.",
        "send_whatsapp": f"I'll WhatsApp {label}: “{message}”. Say yes to send, or cancel.",
    }[name]
    return {"confirm": say, "action": name, "args": {"number": number, "message": message}}


def _front_title() -> str:
    import ctypes

    user32 = ctypes.windll.user32
    buf = ctypes.create_unicode_buffer(256)
    user32.GetWindowTextW(user32.GetForegroundWindow(), buf, 256)
    return buf.value


def _press_enter_in(title_words: tuple[str, ...], wait: float = 12.0) -> bool:
    """Press Enter once the app whose title has one of these words is in front."""
    import ctypes

    end = time.time() + wait
    while time.time() < end:
        if any(w in _front_title().lower() for w in title_words):
            time.sleep(1.5)  # the chat has to finish loading the typed message
            if any(w in _front_title().lower() for w in title_words):
                user32 = ctypes.windll.user32
                user32.keybd_event(0x0D, 0, 0, 0)  # Enter down
                user32.keybd_event(0x0D, 0, 2, 0)  # Enter up
                return True
        time.sleep(0.5)
    return False


def link(action: str, number: str, message: str) -> str:
    q = urllib.parse.quote(message)
    if action == "send_whatsapp":
        return f"whatsapp://send?phone={number.lstrip('+')}&text={q}"
    if action == "send_text":
        return f"sms:{number}?body={q}"
    return f"tel:{number}"


def execute(action: str, args: dict[str, Any]) -> str:
    if action not in ACTIONS:
        return f"Unknown action {action}"
    number, message = str(args.get("number", "")), str(args.get("message", ""))
    if not normalize(number):
        return "That number isn't valid."
    try:
        os.startfile(link(action, number, message))  # type: ignore[attr-defined]  # Windows only
    except OSError:
        app = "WhatsApp Desktop" if action == "send_whatsapp" else "Phone Link"
        return f"{app} isn't installed or set up on this PC. See LAPTOP.md, section 13."
    if action == "phone_call":
        return "Calling through Phone Link. Your phone does the call."
    if action == "send_whatsapp":
        if _press_enter_in(("whatsapp",)):
            return "Sent on WhatsApp."
        return "I opened the WhatsApp chat with your message typed in, but couldn't press Send. Press Enter to send it."
    if _press_enter_in(("phone link",)):
        return "Text sent through Phone Link."
    return "I opened your message with the text filled in, but couldn't press Send. Press Send to finish."


# -- incoming messages (reported by the Android app) ---------------------------------

APPS = {"whatsapp": "WhatsApp message", "sms": "text message", "call": "missed call"}


def announce(kind: str, sender: str) -> str:
    """What Ultron says when the phone reports a new message: the kind and who from,
    never the message itself (it may be private; the user can open it on the phone)."""
    what = APPS.get(kind, "")
    who = re.sub(r"[^\w\s+().'-]", "", str(sender))[:60].strip()
    if not what or not who:
        return ""
    return f"Sir, a {what} from {who}." if kind != "call" else f"Sir, a missed call from {who}."


if __name__ == "__main__":  # self-check of the pure helpers
    assert normalize("+91 98765-43210") == "+919876543210"
    assert normalize("098765 43210") == "+919876543210"
    assert normalize("12") == ""
    assert link("send_whatsapp", "+919876543210", "hi there") == "whatsapp://send?phone=919876543210&text=hi%20there"
    print("phone helpers ok")
