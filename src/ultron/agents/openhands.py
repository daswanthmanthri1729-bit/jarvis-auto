"""OpenHandsAgent -- wraps the real openhands-sdk for AI-driven development.

Requires the ``openhands-sdk`` package (``uv sync --extra openhands``).
For the native CodeAct-style agent, see :mod:`ultron.agents.native_openhands`.
"""

from __future__ import annotations

import os
from typing import Any, Optional

from ultron.agents._stubs import AgentContext, AgentResult, BaseAgent
from ultron.core.events import EventBus
from ultron.core.registry import AgentRegistry
from ultron.engine._stubs import InferenceEngine

# Step cap per request, so a confused agent cannot loop (and spend) without end.
MAX_STEPS = 60


@AgentRegistry.register("openhands")
class OpenHandsAgent(BaseAgent):
    """Agent that wraps the real openhands-sdk package.

    This is a thin adapter that delegates to the ``openhands-sdk``
    library for AI-driven software development tasks.  Requires
    ``openhands-sdk`` to be installed.
    """

    agent_id = "openhands"
    required_capabilities = ("code:execute", "file:read", "file:write")
    _default_temperature = 0.7
    _default_max_tokens = 1024

    def __init__(
        self,
        engine: InferenceEngine,
        model: str,
        *,
        bus: Optional[EventBus] = None,
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None,
        workspace: Optional[str] = None,
        api_key: Optional[str] = None,
        capability_policy: Optional[Any] = None,
        rate_limiter: Optional[Any] = None,
        agent_id: Optional[str] = None,
    ) -> None:
        super().__init__(
            engine,
            model,
            bus=bus,
            temperature=temperature,
            max_tokens=max_tokens,
            capability_policy=capability_policy,
            rate_limiter=rate_limiter,
            agent_id=agent_id,
        )
        self._workspace = workspace or os.getcwd()
        self._api_key = api_key or os.environ.get("LLM_API_KEY", "")

    def run(
        self,
        input: str,
        context: Optional[AgentContext] = None,
        **kwargs: Any,
    ) -> AgentResult:
        denied = self._execution_denied_result()
        if denied is not None:
            return denied
        try:
            from openhands.sdk import LLM, Conversation  # type: ignore[import-untyped]
            from openhands.sdk.conversation import (  # type: ignore[import-untyped]
                get_agent_final_response,
            )
            from openhands.tools.preset.default import (  # type: ignore[import-untyped]
                get_default_agent,
            )
        except ImportError:
            raise ImportError(
                "OpenHandsAgent requires the openhands-sdk package. "
                "Install it with: uv sync --extra openhands"
            ) from None

        self._emit_turn_start(input)

        # Terminal (PowerShell on Windows), file editor and task list; no browser.
        llm = LLM(usage_id="ultron-openhands", **self._llm_settings())
        agent = get_default_agent(llm=llm, cli_mode=True)
        conversation = Conversation(
            agent=agent, workspace=self._workspace, max_iteration_per_run=MAX_STEPS
        )
        conversation.send_message(input)
        conversation.run()
        content = get_agent_final_response(conversation.state.events)

        self._emit_turn_end(turns=1)
        return AgentResult(content=content, turns=1)

    def _llm_settings(self) -> dict[str, Any]:
        """LLM_MODEL (+ LLM_API_KEY, LLM_BASE_URL) if set, else Ultron's own model route."""
        if os.environ.get("LLM_MODEL"):
            return {
                "model": os.environ["LLM_MODEL"],
                "api_key": self._api_key or None,
                "base_url": os.environ.get("LLM_BASE_URL") or None,
            }
        # Same route as the voice brain: OmniRoute, or the provider ULTRON_PROVIDER names.
        from ultron.server.ultron_brain import CLOUD_MODEL, _endpoint

        url, headers, model = _endpoint(CLOUD_MODEL)
        key = headers.get("Authorization", "").removeprefix("Bearer ").strip()
        return {
            "model": f"openai/{model}",  # LiteLLM's name for any OpenAI-compatible API
            "api_key": key or "none",  # OmniRoute needs no key, LiteLLM needs a value
            "base_url": url.removesuffix("/chat/completions"),
        }


__all__ = ["OpenHandsAgent"]
