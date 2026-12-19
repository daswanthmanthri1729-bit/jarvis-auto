"""Tests for OpenHandsAgent (real openhands-sdk wrapper)."""

from __future__ import annotations

from unittest.mock import MagicMock

import pytest

from ultron.agents._stubs import BaseAgent
from ultron.agents.openhands import OpenHandsAgent
from ultron.core.registry import AgentRegistry


class TestOpenHandsAgentRegistration:
    def test_registered(self):
        AgentRegistry.register_value("openhands", OpenHandsAgent)
        assert AgentRegistry.contains("openhands")

    def test_agent_id(self):
        engine = MagicMock()
        engine.engine_id = "mock"
        agent = OpenHandsAgent(engine, "test-model")
        assert agent.agent_id == "openhands"

    def test_does_not_accept_tools(self):
        """Real OpenHandsAgent doesn't use ToolUsingAgent base."""
        assert OpenHandsAgent.accepts_tools is False

    def test_is_base_agent(self):
        assert issubclass(OpenHandsAgent, BaseAgent)


class TestOpenHandsAgentImportError:
    def test_run_without_sdk_raises(self):
        """Running without openhands-sdk installed raises ImportError."""
        engine = MagicMock()
        engine.engine_id = "mock"
        agent = OpenHandsAgent(engine, "test-model")
        with pytest.raises(ImportError, match="openhands-sdk"):
            agent.run("Hello")


class TestOpenHandsAgentConstructor:
    def test_default_workspace(self):
        engine = MagicMock()
        agent = OpenHandsAgent(engine, "test-model")
        assert agent._workspace  # should be cwd

    def test_custom_workspace(self):
        engine = MagicMock()
        agent = OpenHandsAgent(engine, "test-model", workspace="/tmp/test")
        assert agent._workspace == "/tmp/test"

    def test_custom_api_key(self):
        engine = MagicMock()
        agent = OpenHandsAgent(engine, "test-model", api_key="sk-test")
        assert agent._api_key == "sk-test"


class TestOpenHandsAgentModelRoute:
    def test_llm_model_env_wins(self, monkeypatch):
        monkeypatch.setenv("LLM_MODEL", "openai/gpt-x")
        monkeypatch.setenv("LLM_BASE_URL", "http://h/v1")
        agent = OpenHandsAgent(MagicMock(), "m", api_key="k")
        assert agent._llm_settings() == {
            "model": "openai/gpt-x",
            "api_key": "k",
            "base_url": "http://h/v1",
        }

    def test_uses_ultron_provider_route(self, monkeypatch):
        pytest.importorskip("fastapi")
        monkeypatch.delenv("LLM_MODEL", raising=False)
        monkeypatch.setenv("ULTRON_PROVIDER", "custom")
        monkeypatch.setenv("ULTRON_API_BASE", "http://127.0.0.1:9/v1")
        monkeypatch.setenv("ULTRON_API_KEY", "sk-1")
        s = OpenHandsAgent(MagicMock(), "m")._llm_settings()
        assert s["base_url"] == "http://127.0.0.1:9/v1"
        assert s["api_key"] == "sk-1"
        assert s["model"].startswith("openai/")

    def test_omniroute_gets_placeholder_key(self, monkeypatch):
        pytest.importorskip("fastapi")
        monkeypatch.delenv("LLM_MODEL", raising=False)
        monkeypatch.delenv("ULTRON_PROVIDER", raising=False)
        s = OpenHandsAgent(MagicMock(), "m")._llm_settings()
        assert s["api_key"] == "none"
        assert s["model"] == "openai/ultron-free"
        assert not s["base_url"].endswith("/chat/completions")
