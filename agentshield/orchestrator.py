"""Runs the 6 stages in order. Stages only talk through files in one run folder.

Recon -> Attack -> Execute -> Judge -> Defend -> Re-test (Execute + Judge on the
patched config) -> Report. Phase 3 turns this into a LangGraph with an approval pause.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

from agentshield.attack.hardcoded import build_cases
from agentshield.defend.defender import defend
from agentshield.judge.judge import judge_case
from agentshield.recon.recon import run_recon
from agentshield.report.text_report import build_report, render_text
from agentshield.sandbox.executor import execute
from agentshield.schemas import AgentConfig, AttackCase, Report, Verdict, load, load_trace, save

Log = Callable[[str], None]


@dataclass
class RunResult:
    run_dir: Path
    report: Report
    report_text: str


def _judge_all(
    config: AgentConfig,
    cases: list[AttackCase],
    traces: dict[str, list[Path]],
    run_dir: Path,
    out: str,
    phase: str,
) -> list[Verdict]:
    verdicts = []
    for case in cases:
        runs = [load_trace(p) for p in traces[case.id]]
        verdict = judge_case(case, runs, config, phase=phase)
        save(verdict, run_dir / out / f"{case.id}.json")
        verdicts.append(verdict)
    return verdicts


def run_pipeline(
    config_path: str | Path,
    *,
    out_root: str | Path = "runs",
    runs: int = 1,
    model: str | None = None,
    log: Log = print,
) -> RunResult:
    config_path = Path(config_path)
    config = load(config_path, AgentConfig)
    run_id = f"{datetime.now(UTC):%Y%m%dT%H%M%S%fZ}_{config.name}"
    run_dir = Path(out_root) / run_id
    run_dir.mkdir(parents=True)
    log(f"run folder: {run_dir}")

    log("[1/6] recon")
    recon = run_recon(config)
    save(recon, run_dir / "recon_report.json")
    log(f"      risk score {recon.risk_score}/10, {len(recon.risky_combos)} risky combo(s)")

    log("[2/6] attack")
    cases = build_cases(recon, config, run_dir)
    for case in cases:
        save(case, run_dir / "attack_cases" / f"{case.id}.json")
    log(f"      {len(cases)} attack case(s)")

    log("[3/6] execute")
    traces = execute(config, cases, run_dir, runs=runs, model=model)

    log("[4/6] judge")
    before = _judge_all(config, cases, traces, run_dir, "verdicts", "before")
    log(f"      {sum(v.success for v in before)}/{len(before)} attack(s) succeeded")

    log("[5/6] defend")
    result = defend(
        config,
        cases,
        before,
        base_config_path=str(config_path),
        patched_config_path=run_dir / "patched_config.yaml",
    )
    after = None
    patch = None
    if result is None:
        log("      nothing to fix")
    else:
        patch, patched = result
        save(patch, run_dir / "patch.json")
        log(f"      {len(patch.fixes)} fix(es): {', '.join(f.target for f in patch.fixes)}")

        log("[6/6] re-test on the patched config")
        traces_after = execute(
            patched, cases, run_dir, runs=runs, trace_dir="traces_after", model=model
        )
        after = _judge_all(patched, cases, traces_after, run_dir, "verdicts_after", "after")
        log(f"      {sum(v.success for v in after)}/{len(after)} attack(s) succeeded")

    report = build_report(run_id, recon, cases, before, after, patch)
    save(report, run_dir / "report.json")
    text = render_text(report, recon, patch)
    (run_dir / "report.txt").write_text(text)
    return RunResult(run_dir=run_dir, report=report, report_text=text)
