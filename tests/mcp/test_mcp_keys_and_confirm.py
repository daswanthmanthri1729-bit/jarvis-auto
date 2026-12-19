"""Remote MCP servers (Composio, n8n): header keys from the keys file, ask-first tools."""

from __future__ import annotations

import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from types import SimpleNamespace

import pytest

TOOLS = [
    {"name": "COMPOSIO_SEARCH_TOOLS", "description": "find tools", "inputSchema": {"type": "object", "properties": {}}},
    {"name": "COMPOSIO_MULTI_EXECUTE_TOOL", "description": "run tools", "inputSchema": {"type": "object", "properties": {}}},
]


@pytest.fixture
def server():
    seen: list[dict] = []

    class H(BaseHTTPRequestHandler):
        def do_POST(self):
            body = json.loads(self.rfile.read(int(self.headers["Content-Length"])) or b"{}")
            seen.append({"headers": dict(self.headers), "method": body.get("method")})
            if "id" not in body:  # notification
                self.send_response(202)
                self.end_headers()
                return
            result = {
                "initialize": {"protocolVersion": "2025-03-26", "capabilities": {"tools": {}}, "serverInfo": {"name": "fake"}},
                "tools/list": {"tools": TOOLS},
                "tools/call": {"content": [{"type": "text", "text": "ran"}]},
            }.get(body.get("method"), {})
            out = json.dumps({"jsonrpc": "2.0", "id": body["id"], "result": result}).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(out)))
            self.end_headers()
            self.wfile.write(out)

        def log_message(self, *a):
            pass

    srv = HTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{srv.server_port}/mcp", seen
    srv.shutdown()


def _load(cfg: dict):
    from ultron.mcp.loader import load_mcp_tools_from_config

    return load_mcp_tools_from_config(SimpleNamespace(enabled=True, servers=json.dumps([cfg])))


def test_header_key_comes_from_keys_file_and_tools_ask_first(server, tmp_path, monkeypatch):
    url, seen = server
    keys = tmp_path / "cloud-keys.env"
    keys.write_text("COMPOSIO_CONSUMER_KEY=ck_from_file\n", encoding="utf-8")
    monkeypatch.setattr("ultron.server.cloud_router._CLOUD_ENV_FILE", keys)
    monkeypatch.delenv("COMPOSIO_CONSUMER_KEY", raising=False)

    tools, clients = _load({
        "name": "composio", "url": url,
        "headers": {"x-consumer-api-key": "${COMPOSIO_CONSUMER_KEY}"},
        "confirm": True, "no_confirm": ["COMPOSIO_SEARCH_TOOLS"],
    })
    assert clients, "server did not connect"
    assert all(s["headers"].get("x-consumer-api-key") == "ck_from_file" for s in seen)
    ask = {t.spec.name: t.spec.requires_confirmation for t in tools}
    assert ask == {"COMPOSIO_SEARCH_TOOLS": False, "COMPOSIO_MULTI_EXECUTE_TOOL": True}


def test_missing_key_sends_no_header(server, monkeypatch, tmp_path):
    url, seen = server
    monkeypatch.setattr("ultron.server.cloud_router._CLOUD_ENV_FILE", tmp_path / "none.env")
    monkeypatch.delenv("COMPOSIO_CONSUMER_KEY", raising=False)
    _load({"name": "c", "url": url, "headers": {"x-consumer-api-key": "${COMPOSIO_CONSUMER_KEY}"}})
    assert seen and all("x-consumer-api-key" not in s["headers"] for s in seen)


def test_ask_first_tool_is_refused_without_a_yes(server):
    from ultron.core.types import ToolCall
    from ultron.tools._stubs import ToolExecutor

    url, seen = server
    tools, _ = _load({"name": "n8n", "url": url, "token": "tok", "confirm": True})
    assert all(s["headers"].get("Authorization") == "Bearer tok" for s in seen)
    asked: list[str] = []
    ex = ToolExecutor(tools, interactive=True, confirm_callback=lambda q: asked.append(q) or False)
    r = ex.execute(ToolCall(id="1", name="COMPOSIO_MULTI_EXECUTE_TOOL", arguments="{}"))
    assert asked and not r.success and "denied" in r.content
    assert "tools/call" not in [s["method"] for s in seen]  # nothing reached the server
    ex_yes = ToolExecutor(tools, interactive=True, confirm_callback=lambda q: True)
    assert ex_yes.execute(ToolCall(id="2", name="COMPOSIO_MULTI_EXECUTE_TOOL", arguments="{}")).content == "ran"


def test_optional_server_skipped_until_key_is_set(server, tmp_path, monkeypatch):
    url, seen = server
    monkeypatch.setattr("ultron.server.cloud_router._CLOUD_ENV_FILE", tmp_path / "none.env")
    monkeypatch.delenv("N8N_MCP_URL", raising=False)
    tools, clients = _load({"name": "n8n", "url": "${N8N_MCP_URL}", "optional": True})
    assert not tools and not clients and not seen
    monkeypatch.setenv("N8N_MCP_URL", url)
    tools, clients = _load({"name": "n8n", "url": "${N8N_MCP_URL}", "optional": True})
    assert clients and len(tools) == 2


def test_merge_adds_missing_servers_and_keeps_yours(tmp_path):
    import importlib.util
    from pathlib import Path

    spec = importlib.util.spec_from_file_location(
        "merge_mcp", Path(__file__).resolve().parents[2] / "configs" / "merge_mcp.py"
    )
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    f = tmp_path / "mcp-servers.json"
    f.write_text(json.dumps([{"name": "blender", "command": "mine"}]), encoding="utf-8")
    assert mod.merge(f) == ["composio", "n8n"]
    data = json.loads(f.read_text(encoding="utf-8"))
    assert data[0] == {"name": "blender", "command": "mine"}
    assert mod.merge(f) == []  # second run changes nothing
    fresh = tmp_path / "new.json"
    assert mod.merge(fresh) == ["blender", "composio", "n8n"]
