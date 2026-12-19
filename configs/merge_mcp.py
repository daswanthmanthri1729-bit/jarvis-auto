"""Add Ultron's MCP servers to ~/.openjarvis/mcp-servers.json (Setup Ultron.cmd runs this).

Entries already there (same name) are left alone, so your own edits stay.
Composio and n8n are "optional": Ultron skips them until their keys are in
~/.openjarvis/cloud-keys.env (see LAPTOP.md section 12).
"""

from __future__ import annotations

import json
from pathlib import Path

from ultron.core.paths import get_config_dir

REPO = Path(__file__).resolve().parents[1]

SERVERS = [
    {
        "name": "blender",
        "command": "uv",
        "args": ["run", "--no-project", "--with", "mcp~=1.2", "python",
                 (REPO / "blender" / "blender_mcp_server.py").as_posix()],
    },
    {
        # Gmail, Slack, Notion, GitHub, Sheets... through 7 meta-tools.
        "name": "composio",
        "url": "https://connect.composio.dev/mcp",
        "headers": {"x-consumer-api-key": "${COMPOSIO_CONSUMER_KEY}"},
        "optional": True,
        "confirm": True,  # acting in your apps asks first...
        "no_confirm": ["COMPOSIO_SEARCH_TOOLS", "COMPOSIO_GET_TOOL_SCHEMAS",
                       "COMPOSIO_MANAGE_CONNECTIONS"],  # ...looking things up doesn't
    },
    {
        # Your own n8n workflows, through an n8n "MCP Server Trigger" node.
        "name": "n8n",
        "url": "${N8N_MCP_URL}",
        "token": "${N8N_MCP_TOKEN}",
        "optional": True,
        "confirm": True,
    },
]


def merge(path: Path) -> list[str]:
    current = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    have = {s.get("name") for s in current if isinstance(s, dict)}
    added = [s for s in SERVERS if s["name"] not in have]
    if added:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(current + added, indent=2) + "\n", encoding="utf-8")
    return [s["name"] for s in added]


if __name__ == "__main__":
    names = merge(get_config_dir() / "mcp-servers.json")
    print("MCP servers added: " + (", ".join(names) if names else "none (already there)"))
