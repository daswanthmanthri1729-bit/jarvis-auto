"""Ultron's core team: a Chief of Staff that hands work to specialist agents.

Team members are agent templates with ``team = true`` (built-in ones in
``ultron/agents/templates`` or your own in ``~/.openjarvis/templates``).
Each member runs as its own agent and gets only the tools its template lists.

Approvals are enforced here, not left to the prompts:
- a member with ``approval = true`` asks you before it starts;
- tools marked ``requires_confirmation`` (shell commands, git commit) ask
  before every call;
- with no terminal to ask on, the answer is no.
Members never get the ``delegate`` tool, so they cannot start other agents.
"""

from __future__ import annotations

import logging
import sys
import threading
from typing import Any, Callable, Dict, List

logger = logging.getLogger(__name__)

CHIEF = "chief_of_staff"
MAX_PARALLEL = 4
MAX_ASSIGNMENTS = 6

_ASK_LOCK = threading.Lock()  # members run in parallel; one question at a time


def templates() -> Dict[str, Dict[str, Any]]:
    from ultron.agents.manager import AgentManager

    return {t["id"]: t for t in AgentManager.list_templates() if t.get("id")}


def members() -> Dict[str, Dict[str, Any]]:
    return {k: t for k, t in templates().items() if t.get("team")}


def ask_terminal(question: str) -> bool:
    """Yes/no on the terminal. No terminal (scheduled run, server) means no."""
    if sys.stdin is None or not sys.stdin.isatty():
        return False
    import click

    with _ASK_LOCK:
        return click.confirm(question, default=False)


def start_question(name: str, task: str) -> str:
    return f"Let the {name} start on: {task[:300]!r}?"


def roster() -> str:
    return "\n".join(
        f"- {k}: {t.get('description', '')}" for k, t in sorted(members().items())
    )


def _build_tools(names: List[str], engine: Any, model: str, config: Any) -> tuple[list, list]:
    """Registry tools plus any MCP tools (e.g. blender_*) the template names."""
    import ultron.tools  # noqa: F401  (registers tools)
    from ultron.cli.ask import _build_tools as build_registry_tools
    from ultron.core.registry import ToolRegistry

    reg = [n for n in names if ToolRegistry.contains(n)]
    mcp_names = {n for n in names if not ToolRegistry.contains(n)}
    tools = build_registry_tools(reg, config, engine, model)
    clients: list = []
    if mcp_names and config is not None:
        from ultron.mcp.loader import load_mcp_tools_from_config

        mcp_tools, clients = load_mcp_tools_from_config(
            config.tools.mcp,
            allowed_names=mcp_names,
            config_dir=getattr(config, "_config_dir", None),
        )
        tools += mcp_tools
    return tools, clients


def _skill_tools(wanted: List[str], tools: list, config: Any) -> list:
    """The installed skills a template names, as tools. Missing skills are skipped."""
    if not wanted or config is None or not getattr(config.skills, "enabled", True):
        return []
    from pathlib import Path

    from ultron.core.events import EventBus
    from ultron.skills.manager import SkillManager
    from ultron.tools._stubs import ToolExecutor

    bus = EventBus()
    manager = SkillManager(bus)
    manager.discover(paths=[Path(config.skills.skills_dir).expanduser()])
    executor = ToolExecutor(tools, bus, interactive=False)
    names = {f"skill_{w}" for w in wanted}
    return [t for t in manager.get_skill_tools(tool_executor=executor) if t.spec.name in names]


def run_agent(
    agent_id: str,
    task: str,
    *,
    engine: Any,
    model: str,
    config: Any = None,
    ask: Callable[[str], bool] = ask_terminal,
    workspace: str | None = None,
) -> str:
    """Run one team agent on *task* and return its answer as text.

    *workspace* is the folder the Software Engineer works in (default: the current one).
    """
    if config is None:
        from ultron.core.config import load_config

        config = load_config()
    tpl = templates().get(agent_id)
    if tpl is None or not (tpl.get("team") or agent_id == CHIEF):
        return f"There is no team member called {agent_id!r}. The team: {', '.join(sorted(members()))}."
    name = tpl.get("name", agent_id)
    if tpl.get("approval") and not ask(start_question(name, task)):
        return f"The {name} did not start: not approved."

    try:
        if tpl.get("agent_type") == "openhands":
            from ultron.agents.openhands import OpenHandsAgent

            return OpenHandsAgent(engine, model, workspace=workspace).run(task).content or "(no answer)"

        from ultron.agents.orchestrator import OrchestratorAgent

        names = [n for n in tpl.get("tools", []) if n != "delegate" or agent_id == CHIEF]
        tools, clients = _build_tools(names, engine, model, config)
        try:
            tools += _skill_tools(list(tpl.get("skills", [])), tools, config)
        except Exception as exc:  # skills are extra help; the member still works without them
            logger.warning("Skills for %s not loaded: %s", agent_id, exc)
        if agent_id == CHIEF:
            for t in tools:
                if getattr(t, "tool_id", "") == "delegate":
                    t.bind(engine=engine, model=model, config=config, ask=ask)
        prompt = tpl.get("system_prompt_template", "")
        if agent_id == CHIEF:
            prompt += "\n\n## Your team\n" + roster()
        agent = OrchestratorAgent(
            engine,
            model,
            tools=tools,
            system_prompt=prompt,
            max_turns=int(tpl.get("max_turns", 10)),
            temperature=tpl.get("temperature"),
            # one tool call at a time per member keeps 4 parallel members inside
            # the shared 8-worker tool pool
            parallel_tools=agent_id == CHIEF,
            interactive=True,
            confirm_callback=ask,
            agent_id=f"team:{agent_id}",
        )
        agent._mcp_clients = clients  # keep MCP connections open while it runs
        return agent.run(task).content or "(no answer)"
    except Exception as exc:  # one member failing must not sink the others
        logger.exception("Team member %s failed", agent_id)
        return f"The {name} failed: {type(exc).__name__}: {exc}"


def resolve_engine(model_name: str | None = None, engine_key: str | None = None) -> tuple[Any, str, Any]:
    """(engine, model, config) the same way ``ultron ask`` picks them; RuntimeError if none."""
    from ultron.core.config import load_config
    from ultron.core.events import EventBus
    from ultron.engine import get_engine
    from ultron.intelligence import register_builtin_models
    from ultron.security import setup_security

    config = load_config()
    register_builtin_models()
    model = model_name or config.intelligence.default_model or None
    resolved = get_engine(config, engine_key or config.intelligence.preferred_engine or None, model=model)
    if resolved is None:
        raise RuntimeError("No inference engine available. Run `ultron ask hello` for setup help.")
    engine = setup_security(config, resolved[1], EventBus()).engine
    if not model:
        listed = engine.list_models()
        model = listed[0] if listed else config.intelligence.fallback_model
    if not model:
        raise RuntimeError("No model available on the engine.")
    return engine, model, config


def run_many(
    assignments: List[Dict[str, str]], **kw: Any
) -> List[tuple[str, str]]:
    """Run several members at once; returns (member, answer) in the given order."""
    from concurrent.futures import ThreadPoolExecutor

    jobs = assignments[:MAX_ASSIGNMENTS]
    with ThreadPoolExecutor(max_workers=MAX_PARALLEL) as pool:
        answers = list(
            pool.map(lambda a: run_agent(a["agent"], a["task"], **kw), jobs)
        )
    return [(a["agent"], ans) for a, ans in zip(jobs, answers)]
