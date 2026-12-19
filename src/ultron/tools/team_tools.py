"""Team tools: ``delegate`` (Chief of Staff only) and read-only trading analysis.

``stock_signal`` and ``backtest_strategy`` reuse the voice brain's bridges to
trading/ and quant/. They can't place orders: ordering stays a voice action
behind the owner lock and a spoken yes.
"""

from __future__ import annotations

import json
from typing import Any, Callable

from ultron.core.registry import ToolRegistry
from ultron.core.types import ToolResult
from ultron.tools._stubs import BaseTool, ToolSpec


@ToolRegistry.register("delegate")
class DelegateTool(BaseTool):
    """Hand tasks to team members; several assignments run in parallel."""

    tool_id = "delegate"

    def __init__(self) -> None:
        self._kw: dict[str, Any] = {}

    def bind(self, *, engine: Any, model: str, config: Any, ask: Callable[[str], bool]) -> None:
        self._kw = {"engine": engine, "model": model, "config": config, "ask": ask}

    @property
    def spec(self) -> ToolSpec:
        from ultron.agents.team import MAX_ASSIGNMENTS, members

        return ToolSpec(
            name="delegate",
            description=(
                "Give tasks to team members and get their answers back. Put "
                f"independent tasks in one call (up to {MAX_ASSIGNMENTS}); they run "
                "at the same time. Each task must be self-contained: the member "
                "sees only the task text, not this conversation."
            ),
            parameters={
                "type": "object",
                "properties": {
                    "assignments": {
                        "type": "array",
                        "items": {
                            "type": "object",
                            "properties": {
                                "agent": {"type": "string", "enum": sorted(members())},
                                "task": {"type": "string"},
                            },
                            "required": ["agent", "task"],
                        },
                    }
                },
                "required": ["assignments"],
            },
            category="agents",
            timeout_seconds=1800,  # members may work for many minutes
        )

    def execute(self, **params: Any) -> ToolResult:
        from ultron.agents.team import run_many

        if not self._kw:
            return ToolResult(tool_name="delegate", content="Delegation is only available to the Chief of Staff.", success=False)
        raw = params.get("assignments") or []
        if isinstance(raw, str):
            try:
                raw = json.loads(raw)
            except ValueError:
                raw = []
        jobs = [
            {"agent": str(a.get("agent", "")), "task": str(a.get("task", "")).strip()}
            for a in raw
            if isinstance(a, dict) and str(a.get("task", "")).strip()
        ]
        if not jobs:
            return ToolResult(tool_name="delegate", content="No assignments given (each needs an agent and a task).", success=False)
        results = run_many(jobs, **self._kw)
        return ToolResult(
            tool_name="delegate",
            content="\n\n".join(f"## {who}\n{answer}" for who, answer in results),
            success=True,
        )


def _bridge_result(tool: str, out: dict[str, Any]) -> ToolResult:
    return ToolResult(tool_name=tool, content=json.dumps(out), success="error" not in out)


@ToolRegistry.register("stock_signal")
class StockSignalTool(BaseTool):
    tool_id = "stock_signal"

    @property
    def spec(self) -> ToolSpec:
        return ToolSpec(
            name="stock_signal",
            description="Buy/sell/hold signal for an NSE stock from Ultron's trading models (analysis only).",
            parameters={
                "type": "object",
                "properties": {"ticker": {"type": "string", "description": "NSE ticker, e.g. RELIANCE"}},
                "required": ["ticker"],
            },
            category="finance",
            timeout_seconds=200,  # the bridge itself gives up after 180 s
        )

    def execute(self, **params: Any) -> ToolResult:
        from ultron.server.assistant_tools import _stomar

        return _bridge_result("stock_signal", _stomar("signal", str(params.get("ticker", ""))))


@ToolRegistry.register("backtest_strategy")
class BacktestTool(BaseTool):
    tool_id = "backtest_strategy"

    @property
    def spec(self) -> ToolSpec:
        return ToolSpec(
            name="backtest_strategy",
            description="Backtest sma, rsi or macd on a stock's daily prices and compare with buy-and-hold.",
            parameters={
                "type": "object",
                "properties": {
                    "ticker": {"type": "string"},
                    "strategy": {"type": "string", "enum": ["sma", "rsi", "macd"]},
                    "years": {"type": "integer", "minimum": 1, "maximum": 30},
                },
                "required": ["ticker"],
            },
            category="finance",
            timeout_seconds=200,  # the bridge itself gives up after 180 s
        )

    def execute(self, **params: Any) -> ToolResult:
        from ultron.server.assistant_tools import _bridge

        strategy = str(params.get("strategy") or "sma").lower().strip()
        try:
            years = max(1, min(30, int(params.get("years") or 5)))
        except (TypeError, ValueError):
            years = 5
        out = _bridge("quant", "quant_bridge.py", "backtest", str(params.get("ticker", "")), strategy, "--years", str(years))
        return _bridge_result("backtest_strategy", out)
