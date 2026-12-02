"""`agentshield` command line."""

from __future__ import annotations

from pathlib import Path

import typer

from agentshield import __version__, llm

app = typer.Typer(help="AgentShield: red-team and harden a tool-using LLM agent.")


def _cli_approver(patch, run_dir: Path) -> bool:
    typer.echo("\nProposed patch:")
    for f in patch.fixes:
        typer.echo(f"  - {f.fix_type} on {f.target}: {f.reason}")
    typer.echo("")
    typer.echo(patch.config_diff)
    return typer.confirm("Apply this patch and re-test?", default=True)


@app.command()
def run(
    config: Path = typer.Argument(..., exists=True, dir_okay=False, help="Agent config YAML."),
    out: Path = typer.Option(Path("runs"), help="Folder to put the run folder in."),
    runs: int = typer.Option(3, min=1, help="Runs per attack case (LLMs are random)."),
    model: str = typer.Option(
        None,
        help="Model for the target agent, e.g. scripted/naive (offline), groq/..., "
        "ollama_chat/llama3.2. Default: the config's model, else AGENTSHIELD_MODEL.",
    ),
    variants: int = typer.Option(1, min=1, max=3, help="Hiding variants per channel x technique."),
    channel: list[str] = typer.Option(None, help="Only these channels (repeatable)."),
    technique: list[str] = typer.Option(None, help="Only these techniques (repeatable)."),
    fixes: list[str] = typer.Option(
        None, help="Allowed defenses: least_privilege, data_marking, confirmation_gate."
    ),
    approval: bool = typer.Option(False, help="Pause and ask before applying the patch."),
    llm_attacks: bool = typer.Option(False, help="Let the LLM rewrite each payload's wording."),
    llm_defender: bool = typer.Option(False, help="Let the LLM pick fixes and explain them."),
    html: bool = typer.Option(True, help="Also write report.html."),
    benign: bool = typer.Option(True, help="Run the benign-task suite before and after."),
) -> None:
    """Run all 6 stages on CONFIG and write a report. No human input unless --approval."""
    from agentshield.benign import DEFAULT_TASKS
    from agentshield.orchestrator import Settings, run_pipeline

    settings = Settings(
        runs=runs,
        model=model,
        variants=variants,
        channels=channel or None,
        techniques=technique or None,
        llm_attacks=llm_attacks,
        llm_defender=llm_defender,
        approval=approval,
        approver=_cli_approver if approval else None,
        html=html,
        benign_tasks=DEFAULT_TASKS if benign else None,
    )
    if fixes:
        settings.fix_types = set(fixes)
    result = run_pipeline(config, out_root=out, settings=settings, log=typer.echo)
    typer.echo("")
    typer.echo(result.report_text)
    typer.echo(f"Files written to {result.run_dir}")
    if html:
        typer.echo(f"Open the report: {result.run_dir / 'report.html'}")


@app.command()
def benchmark(
    config: list[Path] = typer.Option(
        None, help="Configs to test (repeatable). Default: demo, medium and hardened."
    ),
    model: list[str] = typer.Option(None, help="Models to test (repeatable)."),
    runs: int = typer.Option(3, min=1, help="Runs per attack case."),
    variants: int = typer.Option(1, min=1, max=3, help="Hiding variants (2 = 40 cases)."),
    ablation: bool = typer.Option(True, help="Also test each defense alone."),
    out: Path = typer.Option(Path("benchmark/results"), help="Where to write results."),
) -> None:
    """Run the full benchmark: configs x models x defense sets, with the benign suite."""
    from agentshield.benchmark import run_benchmark

    configs = config or [
        Path("configs/demo_agent.yaml"),
        Path("configs/medium_agent.yaml"),
        Path("configs/hardened_agent.yaml"),
    ]
    out_dir = run_benchmark(
        configs,
        model or [llm.get_model()],
        out_root=out,
        runs=runs,
        variants=variants,
        ablation=ablation,
        log=typer.echo,
    )
    typer.echo((out_dir / "summary.md").read_text())


@app.command()
def graph(
    format: str = typer.Option("mermaid", help="mermaid or json (nodes + edges export)."),
) -> None:
    """Export the pipeline's LangGraph workflow (Mermaid diagram or JSON)."""
    from agentshield.orchestrator import pipeline_json, pipeline_mermaid

    typer.echo(pipeline_json() if format == "json" else pipeline_mermaid())


@app.command("judge-accuracy")
def judge_accuracy() -> None:
    """Score the judge against the labelled traces (AI-drafted labels) in benchmark/judge_eval/."""
    from agentshield.judge.accuracy import main

    main()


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
