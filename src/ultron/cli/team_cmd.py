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

    try:
        engine, model, config = t.resolve_engine(model_name, engine_key)
    except RuntimeError as exc:
        raise click.ClickException(str(exc)) from None
    click.echo(t.run_agent(member or t.CHIEF, text, engine=engine, model=model, config=config))
