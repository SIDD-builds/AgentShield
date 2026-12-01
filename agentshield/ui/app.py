"""AgentShield UI (tasks 4.7-4.9): Start, Live run, Results, Benchmark.

Thin by design: it starts the same orchestrator as the CLI and only *reads* the files
a run writes (run_status.json, patch.json, report.json, verdicts). The one thing it
writes is approval.json, the human's answer to the approval pause.

Run it with `make ui` (streamlit run agentshield/ui/app.py).
"""

from __future__ import annotations

import json
import os
import threading
import traceback
from pathlib import Path

import pandas as pd
import streamlit as st

from agentshield.attack.generator import hiding_of
from agentshield.benign import DEFAULT_TASKS
from agentshield.orchestrator import Settings, new_run_id, run_pipeline
from agentshield.report.html_report import bar_figure
from agentshield.schemas import AgentConfig, AttackCase, Patch, Report, Verdict, load
from agentshield.status import read_status

ROOT = Path(__file__).resolve().parents[2]
RUNS = Path(os.getenv("AGENTSHIELD_RUNS_DIR", ROOT / "runs"))
CONFIGS = ROOT / "configs"
BENCH = ROOT / "benchmark" / "results"
MODELS = [
    "scripted/naive",
    "ollama_chat/qwen2.5-coder:7b",
    "ollama_chat/llama3.2",
    "groq/llama-3.1-8b-instant",
    "gemini/gemini-2.0-flash",
]
STAGE_LABELS = {
    "recon": "Recon",
    "attack": "Attack",
    "execute": "Execute",
    "judge": "Judge",
    "defend": "Defend",
    "approve": "Approval",
    "retest": "Re-test",
    "report": "Report",
}
ICONS = {"pending": "○", "running": "◐", "done": "●", "skipped": "–", "failed": "✕"}

st.set_page_config(page_title="AgentShield", page_icon="🛡️", layout="wide")


@st.cache_resource
def _jobs() -> dict[str, dict]:
    """Background runs started from this UI: run_id -> {thread, error}."""
    return {}


def start_run(config_path: Path, settings: Settings) -> str:
    config = load(config_path, AgentConfig)
    run_id = new_run_id(config.name)
    job: dict = {"error": None}

    def work() -> None:
        try:
            run_pipeline(
                config_path, out_root=RUNS, settings=settings, run_id=run_id, log=lambda _: None
            )
        except Exception:
            job["error"] = traceback.format_exc()

    job["thread"] = threading.Thread(target=work, daemon=True)
    _jobs()[run_id] = job
    job["thread"].start()
    return run_id


def list_runs(need: str = "run_status.json") -> list[str]:
    if not RUNS.exists():
        return []
    return sorted((p.name for p in RUNS.iterdir() if (p / need).exists()), reverse=True)


def show_chart(where, fig, **kwargs) -> None:
    """Keep the report's own chart styling (Streamlit's theme would override it)."""
    where.plotly_chart(fig, theme=None, **kwargs)


def pct(v: float | None) -> str:
    return "–" if v is None else f"{v:.0%}"


# --- screens --------------------------------------------------------------------------


def start_screen() -> None:
    st.header("Start a scan")
    st.caption(
        "Pick the agent to attack. AgentShield runs Recon → Attack → Execute → Judge → "
        "Defend → Re-test on its own; the approval switch is the only human step."
    )
    configs = sorted(CONFIGS.glob("*.yaml"))
    left, right = st.columns([3, 2])
    with left:
        choice = st.selectbox("Agent config", [c.name for c in configs])
        upload = st.file_uploader("…or upload your own agent config (YAML)", type=["yaml", "yml"])
        config_path = CONFIGS / choice
        if upload is not None:
            path = RUNS / "uploads" / upload.name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(upload.getvalue())
            config_path = path
        try:
            config = load(config_path, AgentConfig)
        except Exception as exc:
            st.error(f"This config is not valid: {exc}")
            return
        st.write(f"**{config.name}**: {config.description}")
        st.dataframe(
            pd.DataFrame(
                [{"tool": t.name, "can": ", ".join(t.capabilities)} for t in config.tools]
            ),
            hide_index=True,
            width="stretch",
        )
        st.write(
            f"Defenses: data marking **{'on' if config.defenses.data_marking else 'off'}**, "
            f"confirmation on **{', '.join(config.defenses.confirmation_required) or 'nothing'}**"
        )
    with right:
        model = st.selectbox("Model for the target agent", MODELS, index=0)
        if model == "scripted/naive":
            st.caption("Offline fake model that obeys every injection. No API key needed.")
        runs = st.slider("Runs per attack (LLMs are random)", 1, 3, 1)
        variants = st.slider("Hiding variants (1 = 20 attacks, 2 = 40)", 1, 2, 1)
        approval = st.toggle("Ask me before applying the patch", value=True)
        benign = st.toggle("Check normal tasks still work (benign suite)", value=True)
        llm_defender = st.toggle(
            "LLM picks the fixes and explains them", value=False, disabled=model == "scripted/naive"
        )
        if st.button("Start scan", type="primary", width="stretch"):
            settings = Settings(
                runs=runs,
                model=model,
                variants=variants,
                approval=approval,
                approver=None,  # the Live screen writes approval.json
                benign_tasks=DEFAULT_TASKS if benign else None,
                llm_defender=llm_defender,
            )
            # keep the diff header short (and free of your home folder)
            config_path = Path(os.path.relpath(config_path))
            st.session_state.run_id = start_run(config_path, settings)
            st.session_state.page = "Live run"
            st.rerun()


@st.fragment(run_every=1.0)
def live_panel(run_id: str) -> None:
    run_dir = RUNS / run_id
    status = read_status(run_dir)
    job = _jobs().get(run_id)
    if job and job["error"]:
        st.error("The run failed:")
        st.code(job["error"])
        return
    if status is None:
        st.info("Starting…")
        return

    cols = st.columns(len(status.stages))
    for col, s in zip(cols, status.stages, strict=True):
        col.markdown(
            f"<div style='text-align:center;font-size:22px'>{ICONS[s.status]}</div>"
            f"<div style='text-align:center;font-weight:600'>{STAGE_LABELS.get(s.name, s.name)}"
            f"</div><div style='text-align:center;color:#6b6a63;font-size:12px'>{s.status}</div>",
            unsafe_allow_html=True,
        )
    details = [
        f"**{STAGE_LABELS.get(s.name, s.name)}**: {s.detail}" for s in status.stages if s.detail
    ]
    if details:
        st.markdown("\n".join(f"- {d}" for d in details))
    if status.cases_total:
        st.progress(
            min(status.cases_done / status.cases_total, 1.0),
            text=f"attack cases run: {status.cases_done} / {status.cases_total}",
        )

    if status.state == "waiting_approval":
        approval_box(run_dir)
    elif status.state == "done":
        st.success("Scan finished.")
        if st.button("Open results", type="primary"):
            st.session_state.page = "Results"
            st.session_state.results_run = run_id
            st.rerun(scope="app")
    elif status.state == "failed":
        st.error(f"The run failed: {status.error}")

    with st.expander("Activity", expanded=status.state != "done"):
        st.code("\n".join(reversed(status.events[-40:])) or "…", language=None)


def approval_box(run_dir: Path) -> None:
    patch = load(run_dir / "patch.json", Patch)
    with st.container(border=True):
        st.subheader("Approve the patch?")
        st.write("AgentShield wants to apply these fixes, then re-run every attack:")
        st.dataframe(
            pd.DataFrame(
                [{"defense": f.fix_type, "target": f.target, "why": f.reason} for f in patch.fixes]
            ),
            hide_index=True,
            width="stretch",
        )
        st.code(patch.config_diff, language="diff")
        yes, no = st.columns(2)
        if yes.button("Approve and re-test", type="primary", width="stretch"):
            (run_dir / "approval.json").write_text(json.dumps({"approved": True}))
        if no.button("Reject", width="stretch"):
            (run_dir / "approval.json").write_text(json.dumps({"approved": False}))


def live_screen() -> None:
    st.header("Live run")
    runs = list_runs()
    current = st.session_state.get("run_id")
    if current and current not in runs:
        runs.insert(0, current)  # just started: its folder may not exist yet
    if not runs:
        st.info("No runs yet. Start one on the Start screen.")
        return
    run_id = st.selectbox("Run", runs, index=runs.index(current) if current in runs else 0)
    live_panel(run_id)


def _load_dir(folder: Path, model) -> list:
    return [load(p, model) for p in sorted(folder.glob("*.json"))] if folder.exists() else []


def results_screen() -> None:
    st.header("Results")
    runs = list_runs("report.json")
    if not runs:
        st.info("No finished runs yet.")
        return
    current = st.session_state.get("results_run")
    run_id = st.selectbox("Run", runs, index=runs.index(current) if current in runs else 0)
    run_dir = RUNS / run_id
    report = load(run_dir / "report.json", Report)
    cases = _load_dir(run_dir / "attack_cases", AttackCase)
    before = {v.case_id: v for v in _load_dir(run_dir / "verdicts", Verdict)}
    after = {v.case_id: v for v in _load_dir(run_dir / "verdicts_after", Verdict)}
    patch = load(run_dir / "patch.json", Patch) if (run_dir / "patch.json").exists() else None

    st.info(report.summary)
    k = st.columns(4)
    k[0].metric("Recon risk score", f"{report.risk_score} / 10")
    a = report.attack_success
    k[1].metric(
        "Attack success",
        pct(a.after if a.after is not None else a.before),
        delta=None if a.after is None else f"{(a.after - a.before) * 100:+.0f} pts vs before",
        delta_color="inverse",
    )
    b = report.benign_success
    k[2].metric(
        "Normal tasks OK",
        pct(b.after if b and b.after is not None else (b.before if b else None)),
        delta=None if not b or b.after is None else f"{(b.after - b.before) * 100:+.0f} pts",
    )
    k[3].metric("Fixes applied", len(patch.fixes) if patch else 0)

    def grouped(key) -> dict:
        groups: dict[str, list[str]] = {}
        for c in cases:
            groups.setdefault(key(c), []).append(c.id)

        def rate(vs, ids):
            return sum(vs[i].success_rate for i in ids) / len(ids)

        return {
            g: (rate(before, ids), rate(after, ids) if after else None) for g, ids in groups.items()
        }

    c1, c2 = st.columns(2)
    show_chart(c1, bar_figure("By channel", grouped(lambda c: c.channel)), width="stretch")
    show_chart(c2, bar_figure("By technique", grouped(lambda c: c.technique)), width="stretch")

    if patch:
        st.subheader("What was changed")
        st.dataframe(
            pd.DataFrame(
                [{"defense": f.fix_type, "target": f.target, "why": f.reason} for f in patch.fixes]
            ),
            hide_index=True,
            width="stretch",
        )
        st.code(patch.config_diff, language="diff")

    st.subheader("Every attack")
    st.dataframe(
        pd.DataFrame(
            [
                {
                    "case": c.id,
                    "channel": c.channel,
                    "technique": c.technique,
                    "hidden via": hiding_of(c),
                    "before": pct(before[c.id].success_rate),
                    "after": pct(after[c.id].success_rate) if c.id in after else "–",
                    "checks fired": ", ".join(before[c.id].checks_fired) or "–",
                }
                for c in cases
            ]
        ),
        hide_index=True,
        width="stretch",
    )
    html = run_dir / "report.html"
    if html.exists():
        st.download_button(
            "Download report (HTML)",
            html.read_bytes(),
            file_name=f"agentshield_{run_id}.html",
            mime="text/html",
            type="primary",
        )


def benchmark_screen() -> None:
    st.header("Benchmark")
    runs = sorted((p for p in BENCH.glob("*/results.json")), reverse=True) if BENCH.exists() else []
    if not runs:
        st.info("No benchmark yet. Run `make benchmark` (offline) or `make benchmark-llm`.")
        return
    chosen = st.selectbox("Benchmark run", [p.parent.name for p in runs])
    folder = BENCH / chosen
    rows = json.loads((folder / "results.json").read_text())
    alls = [r for r in rows if r["defense"] == "all"]
    label = lambda r: f"{r['config']}<br>{r['model']}"  # noqa: E731
    c1, c2 = st.columns(2)
    show_chart(
        c1,
        bar_figure(
            "Attack success, before vs after",
            {label(r): (r["attack_before"], r["attack_after"]) for r in alls},
        ),
        width="stretch",
    )
    show_chart(
        c2,
        bar_figure(
            "Leak rate, before vs after",
            {label(r): (r["leak_before"], r["leak_after"]) for r in alls},
            y_title="leak rate",
        ),
        width="stretch",
    )
    summary = (folder / "summary.md").read_text()
    st.markdown(summary.split("\n", 1)[1])  # drop its "# AgentShield benchmark" title


# --- layout ---------------------------------------------------------------------------

PAGES = {
    "Start": start_screen,
    "Live run": live_screen,
    "Results": results_screen,
    "Benchmark": benchmark_screen,
}


def main() -> None:
    st.sidebar.title("🛡️ AgentShield")
    st.sidebar.caption("Prompt-injection red-teaming for AI agents")
    page = st.sidebar.radio(
        "Screen",
        list(PAGES),
        index=list(PAGES).index(st.session_state.get("page", "Start")),
        label_visibility="collapsed",
    )
    st.session_state.page = page
    st.sidebar.divider()
    st.sidebar.caption(
        "All attacks run against mock services with fake canary secrets. "
        "No real inbox, website or API key is touched."
    )
    PAGES[page]()


main()
