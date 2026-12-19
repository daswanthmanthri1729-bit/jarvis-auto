"""``ultron team`` — give a goal to the Chief of Staff, or a task to one member."""

from __future__ import annotations

import click


@click.command()
@click.argument("task", nargs=-1)
@click.option("--member", "-a", default=None, help="Give the task straight to one team member.")
@click.option("--list", "list_team", is_flag=True, help="Show the team.")
@click.option("-m", "--model", "model_name", default=None, help="Model to use.")
@click.option("-e", "--engine", "engine_key", default=None, help="Engine backend.")
def team(task: tuple[str, ...], member: str | None, list_team: bool, model_name: str | None, engine_key: str | None) -> None:
    """Ultron's core team: the Chief of Staff plans, delegates and reports back."""
    from ultron.agents import team as t

    if list_team:
        click.echo(f"{t.CHIEF}: plans, delegates to the team and reports back\n{t.roster()}")
        return
    text = " ".join(task).strip()
    if not text:
        raise click.UsageError('Give a task, e.g.: ultron team "Research the top 5 AI video editors"')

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
        raise click.ClickException("No inference engine available. Run `ultron ask hello` for setup help.")
    _, engine = resolved
    engine = setup_security(config, engine, EventBus()).engine
    if not model:
        listed = engine.list_models()
        model = listed[0] if listed else config.intelligence.fallback_model
    if not model:
        raise click.ClickException("No model available on the engine.")

    click.echo(t.run_agent(member or t.CHIEF, text, engine=engine, model=model, config=config))
