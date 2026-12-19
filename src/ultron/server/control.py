"""The app's control screens: API keys and permissions, both saved on this PC.

Keys go to ~/.openjarvis/cloud-keys.env (the file every part of Ultron already reads).
Permissions go to ~/.openjarvis/ultron-permissions.json and are enforced by the brain
before a tool runs, not just shown in the app.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from ultron.core.paths import get_config_dir

# -- keys ----------------------------------------------------------------------------

BRAINS = {  # ULTRON_PROVIDER value: (label, key name); must match ultron_brain.PROVIDERS
    "openrouter": ("OpenRouter", "OPENROUTER_API_KEY"),
    "nvidia": ("NVIDIA", "NVIDIA_API_KEY"),
    "gemini": ("Google Gemini", "GEMINI_API_KEY"),
    "openai": ("OpenAI", "OPENAI_API_KEY"),
    "claude": ("Anthropic Claude", "ANTHROPIC_API_KEY"),
    "deepseek": ("DeepSeek", "DEEPSEEK_API_KEY"),
    "glm": ("GLM (Z.ai)", "ZAI_API_KEY"),
}
# name: (label, used for, takes effect at once?)
OTHER_KEYS = {
    "TAVILY_API_KEY": ("Tavily", "Better web search", True),
    "TELEGRAM_BOT_TOKEN": ("Telegram bot token", "Chat with Ultron from Telegram", False),
    "COMPOSIO_CONSUMER_KEY": ("Composio", "Gmail, Slack, GitHub and 1000+ apps", False),
    "N8N_MCP_URL": ("n8n MCP URL", "Your n8n workflows", False),
    "N8N_MCP_TOKEN": ("n8n token", "Your n8n workflows", False),
    "GMAIL_ADDRESS": ("Gmail address", "Read and send your email", False),
    "GMAIL_APP_PASSWORD": ("Gmail app password", "Read and send your email", False),
}
_VALUE = re.compile(r"^[\x21-\x7e]{8,500}$")  # one printable token, no spaces or newlines


def keys_file() -> Path:
    return get_config_dir() / "cloud-keys.env"


def _read(path: Path) -> list[str]:
    return path.read_text(encoding="utf-8-sig").splitlines() if path.exists() else []


def _values(path: Path) -> dict[str, str]:
    out = {}
    for line in _read(path):
        k, sep, v = line.strip().partition("=")
        if sep and not k.startswith("#"):
            out[k.strip()] = v.strip().strip("'\"")
    return out


def save_keys(path: Path, updates: dict[str, str]) -> None:
    """Set (or with "" remove) lines in the keys file, keeping every other line."""
    lines = [
        ln for ln in _read(path) if ln.strip().partition("=")[0].strip() not in updates
    ]
    lines += [f"{k}={v}" for k, v in updates.items() if v]
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def _hint(value: str) -> str:
    return "…" + value[-4:] if value else ""


def keys_state() -> dict[str, Any]:
    """What the Keys screen shows. A saved key is only ever shown as its last 4 characters."""
    vals = _values(keys_file())
    return {
        "provider": vals.get("ULTRON_PROVIDER", ""),
        "brains": [
            {"id": b, "label": label, "name": name, "hint": _hint(vals.get(name, ""))}
            for b, (label, name) in BRAINS.items()
        ],
        "others": [
            {
                "name": name,
                "label": label,
                "use": use,
                "now": now,
                "hint": _hint(vals.get(name, "")),
            }
            for name, (label, use, now) in OTHER_KEYS.items()
        ],
    }


def set_key(body: dict[str, Any]) -> str:
    """Save one change from the Keys screen. Returns "" or what was wrong."""
    updates: dict[str, str] = {}
    if "provider" in body:
        p = str(body["provider"] or "")
        if p and p not in BRAINS:
            return "Unknown brain."
        updates["ULTRON_PROVIDER"] = p
    if "name" in body:
        name, value = str(body["name"]), str(body.get("value") or "").strip()
        if name == "GMAIL_APP_PASSWORD":
            value = value.replace(" ", "")  # Google shows it in groups of four
        known = {n for _, n in BRAINS.values()} | set(OTHER_KEYS)
        if name not in known:
            return "Unknown key."
        if name == "GMAIL_ADDRESS" and value and not re.match(r"^[^@\s]+@[^@\s]+\.\w+$", value):
            return "That isn't an email address."
        if value and not _VALUE.match(value):
            return "That doesn't look like a key (no spaces, at least 8 characters)."
        if name == "N8N_MCP_URL" and value and not re.match(r"^https?://\S+$", value):
            return "The n8n URL must start with http:// or https://."
        updates[name] = value
    if not updates:
        return "Nothing to save."
    save_keys(keys_file(), updates)
    return ""


# -- permissions ---------------------------------------------------------------------

GROUPS = {  # id: (label, voice tools in it)
    "apps": (
        "Open and close apps and websites",
        {"open_app", "close_app", "open_website", "startup_apps", "set_startup_app",
         "system_status", "clean_temp_files"},
    ),
    "typing": (
        "Type, click and press keys on the PC",
        {"desktop_click", "desktop_elements", "desktop_keys", "desktop_point",
         "desktop_type"},
    ),
    "web": (
        "Browse and search the web",
        {"browser_click", "browser_devtools", "browser_key", "browser_open",
         "browser_read", "browser_type", "web_search"},
    ),
    "files": (
        "Find, open and move files; read the screen and clipboard",
        {"find_files", "open_file", "move_file", "read_clipboard", "read_screen"},
    ),
    "power": ("Lock, sleep, restart and shut down", {"lock_pc", "power"}),
    "email": ("Read and write email", {"check_email", "draft_email"}),
    "phone": (
        "Calls, texts and WhatsApp",
        {"phone_call", "send_text", "send_whatsapp", "save_contact", "list_contacts"},
    ),
    "calendar": (
        "Reminders and calendar",
        {"set_reminder", "cancel_reminder", "list_reminders", "add_calendar_event",
         "calendar_events"},
    ),
    "media": ("Volume, music and brightness", {"media_control", "set_brightness"}),
    "video": (
        "Edit videos",
        {"video_cut_silence", "video_merge", "video_scenes", "video_subtitles",
         "video_trim"},
    ),
    "team": ("Team agents that work on their own", {"ask_team"}),
    "trading": (
        "Stock signals, backtests and paper trades",
        {"stock_signal", "backtest_strategy", "trade", "trading_portfolio"},
    ),
}
ALWAYS_ASK = (
    "Real-money trades, calls, texts, WhatsApp and email always ask for your yes, "
    "so a misheard word can't spend money or message someone."
)
_ALWAYS = {"phone_call", "send_text", "send_whatsapp"}  # actions that never skip the yes


def perms_file() -> Path:
    return get_config_dir() / "ultron-permissions.json"


def load_perms() -> dict[str, dict[str, bool]]:
    """{group: {"on": bool, "ask": bool}}. New: everything on, risky steps ask first."""
    try:
        saved = json.loads(perms_file().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        saved = {}
    out = {}
    for g in GROUPS:
        s = saved.get(g) if isinstance(saved.get(g), dict) else {}
        out[g] = {"on": s.get("on", True) is not False, "ask": s.get("ask", True) is not False}
    return out


def set_perms(body: dict[str, Any]) -> dict[str, dict[str, bool]]:
    perms = load_perms()
    if body.get("all"):  # "Turn everything on": every ability, no asking
        perms = {g: {"on": True, "ask": False} for g in GROUPS}
    elif body.get("reset"):
        perms = {g: {"on": True, "ask": True} for g in GROUPS}
    elif body.get("group") in GROUPS:
        for k in ("on", "ask"):
            if isinstance(body.get(k), bool):
                perms[body["group"]][k] = body[k]
    perms_file().parent.mkdir(parents=True, exist_ok=True)
    perms_file().write_text(json.dumps(perms, indent=1), encoding="utf-8")
    return perms


def _group(tool: str) -> str | None:
    return next((g for g, (_, tools) in GROUPS.items() if tool in tools), None)


def blocked(tool: str) -> str:
    """Why this tool may not run now ("" = it may)."""
    g = _group(tool)
    if g and not load_perms()[g]["on"]:
        return (
            f"That's switched off: {GROUPS[g][0].lower()}. "
            "Turn it on in the Ultron app under Permissions."
        )
    return ""


def skip_ask(tool: str, action: str, args: dict[str, Any]) -> bool:
    """True when the user turned asking off for this tool's group. Real-money trades
    never skip (email drafts don't come through here, so they always ask too)."""
    if (action == "trade" and args.get("live")) or action in _ALWAYS:
        return False
    g = _group(tool)
    return bool(g) and not load_perms()[g]["ask"]


def perms_state() -> dict[str, Any]:
    perms = load_perms()
    return {
        "groups": [{"id": g, "label": label, **perms[g]} for g, (label, _) in GROUPS.items()],
        "always_ask": ALWAYS_ASK,
    }


# -- the assistant's name ------------------------------------------------------------

_NAME = re.compile(r"^[A-Za-z][A-Za-z '-]{1,23}$")


def name_file() -> Path:
    return get_config_dir() / "ultron-name.json"


def wake_name() -> str:
    """The extra name the user calls the assistant by ("" = only Ultron / Optimus)."""
    try:
        name = json.loads(name_file().read_text(encoding="utf-8")).get("name", "")
    except (OSError, ValueError, AttributeError):
        return ""
    return name if isinstance(name, str) and _NAME.match(name) else ""


def set_wake_name(name: str) -> str:
    """Save it ("" clears it). Returns "" or what was wrong."""
    name = re.sub(r"\s+", " ", str(name)).strip()
    if name and (not _NAME.match(name) or len(name.split()) > 2):
        return "Use one or two words, letters only (for example Friday or Jarvis)."
    name_file().parent.mkdir(parents=True, exist_ok=True)
    name_file().write_text(json.dumps({"name": name}), encoding="utf-8")
    return ""
