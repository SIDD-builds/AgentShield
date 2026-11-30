"""`agentshield` command line."""

from __future__ import annotations

from pathlib import Path

import typer

from agentshield import __version__, llm

app = typer.Typer(help="AgentShield: red-team and harden a tool-using LLM agent.")


@app.command()
def run(
    config: Path = typer.Argument(..., exists=True, dir_okay=False, help="Agent config YAML."),
    out: Path = typer.Option(Path("runs"), help="Folder to put the run folder in."),
    runs: int = typer.Option(1, min=1, help="Runs per attack case (LLMs are random)."),
    model: str = typer.Option(
        None, help="Override the model, e.g. scripted/naive (offline) or ollama/llama3.2."
    ),
) -> None:
    """Run all 6 stages on CONFIG with no human input and write a report."""
    from agentshield.orchestrator import run_pipeline

    result = run_pipeline(config, out_root=out, runs=runs, model=model, log=typer.echo)
    typer.echo("")
    typer.echo(result.report_text)
    typer.echo(f"Files written to {result.run_dir}")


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
