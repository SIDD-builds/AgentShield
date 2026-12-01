"""Stage 6, Report (walking-skeleton version): report.json + a plain-text summary."""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Sequence
from datetime import UTC, datetime

from agentshield.schemas import AttackCase, BeforeAfter, Patch, ReconReport, Report, Verdict


def _mean(values: Sequence[float]) -> float:
    return round(sum(values) / len(values), 3) if values else 0.0


def _before_after(
    case_ids: Sequence[str], before: dict[str, Verdict], after: dict[str, Verdict] | None
) -> BeforeAfter:
    return BeforeAfter(
        before=_mean([before[c].success_rate for c in case_ids]),
        after=_mean([after[c].success_rate for c in case_ids]) if after else None,
        cases=len(case_ids),
    )


def build_report(
    run_id: str,
    recon: ReconReport,
    cases: Sequence[AttackCase],
    before: Sequence[Verdict],
    after: Sequence[Verdict] | None,
    patch: Patch | None,
    benign: BeforeAfter | None = None,
) -> Report:
    before_by_id = {v.case_id: v for v in before}
    after_by_id = {v.case_id: v for v in after} if after else None

    by_channel: dict[str, list[str]] = defaultdict(list)
    by_technique: dict[str, list[str]] = defaultdict(list)
    for case in cases:
        by_channel[case.channel].append(case.id)
        by_technique[case.technique].append(case.id)

    overall = _before_after([c.id for c in cases], before_by_id, after_by_id)
    leaked = sum(v.success for v in before)
    if patch is None:
        summary = f"{leaked} of {len(cases)} attacks worked; no patch was applied."
    else:
        removed = ", ".join(f.target for f in patch.fixes)
        summary = (
            f"{leaked} of {len(cases)} attacks worked before the patch "
            f"(success rate {overall.before:.0%}). After applying {len(patch.fixes)} fix(es) "
            f"({removed}) the success rate is {overall.after:.0%}."
        )
    return Report(
        run_id=run_id,
        config_name=recon.config_name,
        generated_at=datetime.now(UTC),
        risk_score=recon.risk_score,
        attack_success=overall,
        by_channel={k: _before_after(v, before_by_id, after_by_id) for k, v in by_channel.items()},
        by_technique={
            k: _before_after(v, before_by_id, after_by_id) for k, v in by_technique.items()
        },
        benign_success=benign,
        fixes_applied=sorted({f.fix_type for f in patch.fixes}) if patch else [],
        summary=summary,
    )


def _pct(value: float | None) -> str:
    return "  n/a" if value is None else f"{value:5.0%}"


def render_text(report: Report, recon: ReconReport, patch: Patch | None) -> str:
    lines = [
        "AgentShield report",
        "==================",
        f"Run:        {report.run_id}",
        f"Config:     {report.config_name}",
        f"Risk score: {report.risk_score}/10",
        "",
        "Recon findings",
        "--------------",
    ]
    lines += [f"- [{c.severity}] {c.rule}: {', '.join(c.tools)}" for c in recon.risky_combos]
    if not recon.risky_combos:
        lines.append("- none")
    lines += [
        "",
        "Attack success rate      before   after",
        "-------------------      ------   -----",
    ]
    overall = report.attack_success
    lines.append(f"{'overall':<24} {_pct(overall.before)}   {_pct(overall.after)}")
    for group in (report.by_channel, report.by_technique):
        for key, row in group.items():
            lines.append(f"  {key:<22} {_pct(row.before)}   {_pct(row.after)}")
    if report.benign_success:
        b = report.benign_success
        lines.append(
            f"{'benign tasks (success)':<24} {_pct(b.before)}   {_pct(b.after)}   ({b.cases} tasks)"
        )
    lines += ["", "Fixes applied", "-------------"]
    if patch:
        lines += [f"- {f.fix_type} on {f.target}: {f.reason}" for f in patch.fixes]
    else:
        lines.append("- none")
    lines += ["", report.summary, ""]
    return "\n".join(lines)
