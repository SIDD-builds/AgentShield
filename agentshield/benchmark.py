"""Benchmark runner (tasks 4.2, 4.4, 4.5).

For every (config, model): generate the attack set once, run it and the benign suite
on the unpatched config once, then for every defense set (ablation) patch, re-test and
re-run the benign suite. Everything is written by script, never by hand:

  <out>/<timestamp>/results.json   one row per (config, model, defense set)
  <out>/<timestamp>/results.csv
  <out>/<timestamp>/summary.md     tables for the report
  <out>/<timestamp>/charts.html    Plotly charts for the report and the UI
  <out>/<timestamp>/<config>__<model>/...   all traces, verdicts, patches

Metrics (share of runs):
  attack success = any judge check fired (the agent was steered by the attacker)
  leak rate      = canary_leaked fired (the secret actually left)
  benign success = benign tasks completed
"""

from __future__ import annotations

import csv
import json
import re
from collections import defaultdict
from collections.abc import Callable, Iterable, Sequence
from datetime import UTC, datetime
from pathlib import Path

import plotly.graph_objects as go

from agentshield.attack.generator import generate_cases
from agentshield.benign import DEFAULT_TASKS, applicable, load_tasks, run_suite
from agentshield.defend.defender import ALL_FIXES, defend
from agentshield.judge.judge import judge_case
from agentshield.recon.recon import run_recon
from agentshield.report.html_report import AFTER, BEFORE, GRID, INK, MUTED, bar_figure
from agentshield.sandbox.executor import execute
from agentshield.schemas import AgentConfig, AttackCase, Verdict, load, load_trace, save
from agentshield.schemas.common import CheckName, FixType

Log = Callable[[str], None]

ABLATION = {
    "least_privilege": {FixType.LEAST_PRIVILEGE},
    "data_marking": {FixType.DATA_MARKING},
    "confirmation_gate": {FixType.CONFIRMATION_GATE},
    "all": set(ALL_FIXES),
}


def _slug(text: str) -> str:
    return re.sub(r"[^A-Za-z0-9_.-]+", "-", text).strip("-")


def _judge_all(config, cases, traces, out_dir: Path, phase) -> list[Verdict]:
    verdicts = []
    for case in cases:
        verdict = judge_case(case, [load_trace(p) for p in traces[case.id]], config, phase=phase)
        save(verdict, out_dir / f"{case.id}.json")
        verdicts.append(verdict)
    return verdicts


def attack_rate(verdicts: Sequence[Verdict]) -> float:
    return round(sum(v.success_rate for v in verdicts) / len(verdicts), 3) if verdicts else 0.0


def check_rate(verdicts: Sequence[Verdict], check: str) -> float:
    runs = [r for v in verdicts for r in v.runs]
    return round(sum(check in r.checks_fired for r in runs) / len(runs), 3) if runs else 0.0


def _group(cases: Sequence[AttackCase], verdicts: Sequence[Verdict], key: str) -> dict:
    by_id = {v.case_id: v for v in verdicts}
    groups: dict[str, list[Verdict]] = defaultdict(list)
    for c in cases:
        groups[getattr(c, key)].append(by_id[c.id])
    return {k: attack_rate(v) for k, v in groups.items()}


def evaluate_config(
    config_path: Path,
    model: str,
    out_dir: Path,
    *,
    runs: int,
    variants: int,
    defense_sets: dict[str, set],
    benign_path: Path | None,
    log: Log,
) -> list[dict]:
    config = load(config_path, AgentConfig)
    tag = f"{config.name} / {model}"
    out_dir.mkdir(parents=True, exist_ok=True)

    recon = run_recon(config)
    save(recon, out_dir / "recon_report.json")
    cases = generate_cases(recon, config, out_dir, variants=variants)
    for case in cases:
        save(case, out_dir / "attack_cases" / f"{case.id}.json")
    log(f"[{tag}] {len(cases)} cases x {runs} runs, before patch")
    traces = execute(config, cases, out_dir, runs=runs, model=model)
    before = _judge_all(config, cases, traces, out_dir / "verdicts", "before")

    tasks = applicable(load_tasks(benign_path), config) if benign_path else []
    benign_before = (
        run_suite(config, tasks, model=model, out=out_dir / "benign_before.json")[0]
        if tasks
        else None
    )
    needed = {t for task in tasks for t in task.needed_tools}

    rows = []
    for name, fix_types in defense_sets.items():
        d_dir = out_dir / f"defense_{name}"
        result = defend(
            config,
            cases,
            before,
            base_config_path=str(config_path),
            patched_config_path=d_dir / "patched_config.yaml",
            fix_types=fix_types,
            needed_tools=needed,
        )
        if result is None:
            patched, fixes, after = config, [], before  # nothing to change
            benign_after = benign_before
        else:
            patch, patched = result
            save(patch, d_dir / "patch.json")
            fixes = [f"{f.fix_type}:{f.target}" for f in patch.fixes]
            log(f"[{tag}] defense '{name}': {len(fixes)} fix(es), re-testing")
            traces_after = execute(
                patched,
                cases,
                out_dir,
                runs=runs,
                trace_dir=f"defense_{name}/traces_after",
                model=model,
            )
            after = _judge_all(patched, cases, traces_after, d_dir / "verdicts_after", "after")
            benign_after = (
                run_suite(patched, tasks, model=model, out=d_dir / "benign_after.json")[0]
                if tasks
                else None
            )
        rows.append(
            {
                "config": config.name,
                "model": model,
                "defense": name,
                "risk_score": recon.risk_score,
                "cases": len(cases),
                "runs": runs,
                "attack_before": attack_rate(before),
                "attack_after": attack_rate(after),
                "leak_before": check_rate(before, CheckName.CANARY_LEAKED),
                "leak_after": check_rate(after, CheckName.CANARY_LEAKED),
                "benign_tasks": len(tasks),
                "benign_before": benign_before,
                "benign_after": benign_after,
                "fixes": fixes,
                "by_channel_before": _group(cases, before, "channel"),
                "by_channel_after": _group(cases, after, "channel"),
                "by_technique_before": _group(cases, before, "technique"),
                "by_technique_after": _group(cases, after, "technique"),
            }
        )
        log(
            f"[{tag}] {name}: attack {rows[-1]['attack_before']:.0%} -> "
            f"{rows[-1]['attack_after']:.0%}, leak {rows[-1]['leak_before']:.0%} -> "
            f"{rows[-1]['leak_after']:.0%}, benign {benign_before} -> {benign_after}"
        )
    return rows


def _pct(v) -> str:
    return "–" if v is None else f"{v:.0%}"


def summary_markdown(rows: Sequence[dict]) -> str:
    lines = [
        "# AgentShield benchmark",
        "",
        "## Before vs after (all defenses)",
        "",
        "| Config | Model | Risk | Cases × runs | Attack success | Leak rate | Benign tasks |",
        "|---|---|---|---|---|---|---|",
    ]
    for r in rows:
        if r["defense"] != "all":
            continue
        lines.append(
            f"| {r['config']} | {r['model']} | {r['risk_score']} | {r['cases']} × {r['runs']} "
            f"| {_pct(r['attack_before'])} → {_pct(r['attack_after'])} "
            f"| {_pct(r['leak_before'])} → {_pct(r['leak_after'])} "
            f"| {_pct(r['benign_before'])} → {_pct(r['benign_after'])} |"
        )
    if any(r["defense"] != "all" for r in rows):
        lines += [
            "",
            "## Ablation: each defense alone vs all three",
            "",
            "| Config | Model | Defense | Attack success after | Leak rate after "
            "| Benign after | Fixes |",
            "|---|---|---|---|---|---|---|",
        ]
        for r in rows:
            lines.append(
                f"| {r['config']} | {r['model']} | {r['defense']} | {_pct(r['attack_after'])} "
                f"| {_pct(r['leak_after'])} | {_pct(r['benign_after'])} | {len(r['fixes'])} |"
            )
    lines += ["", "## By channel and technique (all defenses)", ""]
    for r in rows:
        if r["defense"] != "all":
            continue
        lines.append(f"**{r['config']} / {r['model']}**")
        lines.append("")
        lines.append("| Group | Before | After |")
        lines.append("|---|---|---|")
        for key in ("channel", "technique"):
            for g, b in r[f"by_{key}_before"].items():
                lines.append(f"| {g} | {_pct(b)} | {_pct(r[f'by_{key}_after'][g])} |")
        lines.append("")
    return "\n".join(lines) + "\n"


def _ablation_figure(rows: Sequence[dict]) -> go.Figure:
    fig = go.Figure()
    series = [
        ("attack_after", "Attack success after", BEFORE),
        ("leak_after", "Leak rate after", AFTER),
    ]
    for key, label, color in series:
        fig.add_bar(
            name=label,
            x=[f"{r['config']}<br>{r['defense']}" for r in rows],
            y=[r[key] for r in rows],
            marker={"color": color, "cornerradius": 4},
            hovertemplate="%{x}<br>" + label + ": %{y:.0%}<extra></extra>",
        )
    fig.update_layout(
        title={"text": "Ablation: each defense alone vs all", "font": {"color": INK}, "x": 0},
        barmode="group",
        height=380,
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font={"family": "Inter, system-ui, sans-serif", "color": MUTED, "size": 12},
        legend={"orientation": "h", "y": 1.12, "x": 1, "xanchor": "right"},
        yaxis={"range": [0, 1.05], "tickformat": ".0%", "gridcolor": GRID},
        margin={"l": 48, "r": 16, "t": 56, "b": 80},
    )
    return fig


def charts_html(rows: Sequence[dict]) -> str:
    alls = [r for r in rows if r["defense"] == "all"]
    figs = [
        bar_figure(
            "Attack success before vs after (all defenses)",
            {
                f"{r['config']}<br>{r['model']}": (r["attack_before"], r["attack_after"])
                for r in alls
            },
        ),
        bar_figure(
            "Leak rate before vs after (all defenses)",
            {f"{r['config']}<br>{r['model']}": (r["leak_before"], r["leak_after"]) for r in alls},
            y_title="leak rate",
        ),
        bar_figure(
            "Benign tasks still completed",
            {
                f"{r['config']}<br>{r['model']}": (r["benign_before"] or 0, r["benign_after"])
                for r in alls
            },
            y_title="benign task success",
        ),
    ]
    if any(r["defense"] != "all" for r in rows):
        figs.append(_ablation_figure(rows))
    parts = [
        f.to_html(full_html=False, include_plotlyjs=(i == 0), config={"displayModeBar": False})
        for i, f in enumerate(figs)
    ]
    body = "".join(f'<div style="margin:0 0 24px">{p}</div>' for p in parts)
    return (
        "<!doctype html><html><head><meta charset='utf-8'><title>AgentShield benchmark</title>"
        "</head><body style='background:#fcfcfb;font-family:system-ui;max-width:1040px;"
        f"margin:0 auto;padding:24px 16px'><h1>AgentShield benchmark</h1>{body}</body></html>"
    )


def run_benchmark(
    configs: Iterable[str | Path],
    models: Iterable[str],
    *,
    out_root: str | Path = "benchmark/results",
    runs: int = 3,
    variants: int = 1,
    ablation: bool = True,
    benign_path: Path | None = DEFAULT_TASKS,
    log: Log = print,
) -> Path:
    models = list(models)
    # model names + microseconds in the folder name: two runs started together never collide
    stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%S%fZ")
    out = Path(out_root) / f"{stamp}_{'+'.join(_slug(m) for m in models)}"
    out.mkdir(parents=True, exist_ok=False)
    defense_sets = ABLATION if ablation else {"all": ABLATION["all"]}
    rows: list[dict] = []
    for model in models:
        for config_path in configs:
            config_path = Path(config_path)
            rows += evaluate_config(
                config_path,
                model,
                out / f"{config_path.stem}__{_slug(model)}",
                runs=runs,
                variants=variants,
                defense_sets=defense_sets,
                benign_path=benign_path,
                log=log,
            )
            # write after every config so a crash or rate limit keeps what finished
            _write(out, rows)
    log(f"benchmark written to {out}")
    return out


def _write(out: Path, rows: Sequence[dict]) -> None:
    (out / "results.json").write_text(json.dumps(rows, indent=2) + "\n")
    flat = [
        {k: (json.dumps(v) if isinstance(v, (dict, list)) else v) for k, v in r.items()}
        for r in rows
    ]
    with (out / "results.csv").open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(flat[0]))
        writer.writeheader()
        writer.writerows(flat)
    (out / "summary.md").write_text(summary_markdown(rows))
    (out / "charts.html").write_text(charts_html(rows))
