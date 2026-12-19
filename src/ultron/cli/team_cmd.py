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


@click.command()
@click.argument("idea", nargs=-1)
@click.option("--status", is_flag=True, help="Show the standup for the current startup.")
@click.option("--done", "done_step", default=None, help="Tick off one of your own steps, e.g. --done 'sent the outreach'.")
@click.option("-m", "--model", "model_name", default=None, help="Model to use.")
@click.option("-e", "--engine", "engine_key", default=None, help="Engine backend.")
def startup(idea: tuple[str, ...], status: bool, done_step: str | None, model_name: str | None, engine_key: str | None) -> None:
    """Startup mode: the team turns an idea into research, a spec, design, a launch plan, money and a pitch."""
    from ultron.agents import startup as s
    from ultron.agents import team as t

    if status or done_step:
        board = s.load()
        if board and done_step and not s.tick(board, done_step):
            click.echo("No open step matches that.")
        click.echo(s.standup(board))
        return
    text = " ".join(idea).strip()
    if not text:
        raise click.UsageError('Give the idea, e.g.: ultron startup "An app that plans meals from what is in the fridge"')
    try:
        engine, model, config = t.resolve_engine(model_name, engine_key)
    except RuntimeError as exc:
        raise click.ClickException(str(exc)) from None
    board = s.start(text)
    click.echo(f"Startup folder: {board['folder']}")
    s.run_team(
        board,
        lambda member, prompt: t.run_agent(member, prompt, engine=engine, model=model, config=config),
        lambda task: click.echo(f"Done: {task['title']} ({task['report']})"),
    )
    click.echo(s.standup(board))
