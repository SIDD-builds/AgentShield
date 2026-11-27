"""`agentshield` command line. The real `run` pipeline arrives in Phase 2 (task 2.9)."""

from __future__ import annotations

import typer

from agentshield import __version__, llm

app = typer.Typer(help="AgentShield: red-team and harden a tool-using LLM agent.")


@app.command()
def version() -> None:
    """Print the AgentShield version."""
    typer.echo(__version__)


@app.command()
def ping(prompt: str = "Reply with the single word: pong") -> None:
    """Make one LLM call through the shared wrapper to check your key works."""
    typer.echo(f"model: {llm.get_model()}")
    typer.echo(llm.complete(prompt))


if __name__ == "__main__":
    app()
