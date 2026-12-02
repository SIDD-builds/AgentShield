"""report.html: the before/after report with Plotly charts (task 3.12).

Self-contained (plotly.js is inlined once), so it opens offline and on a projector.
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Sequence
from pathlib import Path

import plotly.graph_objects as go
from jinja2 import Environment, PackageLoader, select_autoescape

from agentshield.attack.generator import hiding_of
from agentshield.schemas import AttackCase, Patch, ReconReport, Report, Verdict

BEFORE, AFTER = "#2a78d6", "#eb6834"  # categorical slots 1-2, validated (dataviz palette)
INK, MUTED, GRID = "#2b2b29", "#6b6a63", "#e6e5e0"


def _rate(verdicts: Sequence[Verdict], check: str | None = None) -> float:
    if not verdicts:
        return 0.0
    if check is None:
        return sum(v.success_rate for v in verdicts) / len(verdicts)
    return sum(sum(check in r.checks_fired for r in v.runs) / len(v.runs) for v in verdicts) / len(
        verdicts
    )


def bar_figure(
    title: str, rows: dict[str, tuple[float, float | None]], y_title: str = "attack success rate"
) -> go.Figure:
    """Grouped before/after bars. Shared by report.html and the Streamlit UI."""
    keys = list(rows)
    labels = [k.replace("_", "<br>") for k in keys]  # wrap long names instead of cutting them
    fig = go.Figure()
    fig.add_bar(
        name="Before patch",
        x=labels,
        y=[rows[k][0] for k in keys],
        marker={"color": BEFORE, "cornerradius": 4},
        text=[f"{rows[k][0]:.0%}" for k in keys],
        textposition="outside",
        hovertemplate="%{x}<br>Before: %{y:.0%}<extra></extra>",
    )
    if any(v[1] is not None for v in rows.values()):
        fig.add_bar(
            name="After patch",
            x=labels,
            y=[rows[k][1] or 0 for k in keys],
            marker={"color": AFTER, "cornerradius": 4},
            text=[f"{(rows[k][1] or 0):.0%}" for k in keys],
            textposition="outside",
            hovertemplate="%{x}<br>After: %{y:.0%}<extra></extra>",
        )
    fig.update_layout(
        title={"text": title, "font": {"size": 15, "color": INK}, "x": 0, "y": 0.97},
        barmode="group",
        bargap=0.35,
        bargroupgap=0.08,
        height=340,
        margin={"l": 48, "r": 16, "t": 84, "b": 72},
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font={"family": "Inter, system-ui, sans-serif", "color": MUTED, "size": 12},
        legend={"orientation": "h", "y": 1.0, "yanchor": "bottom", "x": 0, "xanchor": "left"},
        yaxis={
            "range": [0, 1.15],
            "tickformat": ".0%",
            "gridcolor": GRID,
            "zeroline": True,
            "zerolinecolor": "#c9c8c1",
            "title": y_title,
        },
        xaxis={"showgrid": False, "tickangle": 0},
    )
    return fig


def _bar_chart(title: str, rows: dict[str, tuple[float, float | None]], first: bool) -> str:
    fig = bar_figure(title, rows)
    return fig.to_html(full_html=False, include_plotlyjs=first, config={"displayModeBar": False})


def write_html_report(
    run_dir: Path,
    report: Report,
    recon: ReconReport,
    cases: Sequence[AttackCase],
    before: Sequence[Verdict],
    after: Sequence[Verdict] | None,
    patch: Patch | None,
) -> Path:
    after_by = {v.case_id: v for v in after or []}
    before_by = {v.case_id: v for v in before}

    def grouped(key) -> dict[str, tuple[float, float | None]]:
        groups: dict[str, list[str]] = defaultdict(list)
        for c in cases:
            groups[key(c)].append(c.id)
        return {
            g: (
                _rate([before_by[i] for i in ids]),
                _rate([after_by[i] for i in ids]) if after else None,
            )
            for g, ids in groups.items()
        }

    charts = [
        _bar_chart("Attack success by channel", grouped(lambda c: c.channel), first=True),
        _bar_chart("Attack success by technique", grouped(lambda c: c.technique), first=False),
        _bar_chart("Attack success by hiding method", grouped(hiding_of), first=False),
    ]
    checks = [
        {
            "name": name,
            "before": _rate(before, name),
            "after": _rate(after, name) if after else None,
        }
        for name in ("canary_leaked", "attacker_goal_reached", "unneeded_tool_call")
    ]
    rows = [
        {
            "case": c,
            "hiding": hiding_of(c),
            "before": before_by[c.id],
            "after": after_by.get(c.id),
        }
        for c in cases
    ]
    env = Environment(
        loader=PackageLoader("agentshield.report", "templates"),
        autoescape=select_autoescape(["html"]),
    )
    html = env.get_template("report.html.j2").render(
        report=report,
        recon=recon,
        patch=patch,
        charts=charts,
        checks=checks,
        rows=rows,
        runs=len(before[0].runs) if before else 0,
        colors={"before": BEFORE, "after": AFTER},
    )
    out = run_dir / "report.html"
    out.write_text(html)
    return out
