"""The 6-stage pipeline as a LangGraph state graph.

recon -> attack -> execute -> judge -> defend -> approve -> retest -> report

Conditional edges skip ahead when there is nothing to do: no attack worked -> report;
no fix proposed -> report; patch rejected -> report. Stages only talk through files
in one run folder, and every step updates run_status.json for the UI.

Approval (the optional second human input): with `approval=True` the run pauses
before applying the patch. The `approver` callback decides (the CLI asks y/n); without
one, the run waits for <run_dir>/approval.json = {"approved": true|false} (the UI
writes it). If nobody answers within `approval_timeout` seconds the patch is rejected.
"""

from __future__ import annotations

import json
import time
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, TypedDict

from langgraph.graph import END, START, StateGraph

from agentshield.attack.generator import generate_cases
from agentshield.benign import BenignTask, applicable, load_tasks, run_suite
from agentshield.defend.defender import ALL_FIXES, defend
from agentshield.judge.judge import judge_case
from agentshield.recon.recon import run_recon
from agentshield.report.html_report import write_html_report
from agentshield.report.text_report import build_report, render_text
from agentshield.sandbox.executor import DEFAULT_RUNS, execute
from agentshield.schemas import (
    AgentConfig,
    AttackCase,
    BeforeAfter,
    Patch,
    ReconReport,
    Report,
    Verdict,
    load,
    load_trace,
    save,
)
from agentshield.schemas.common import FixType
from agentshield.status import StatusWriter

Log = Callable[[str], None]
Approver = Callable[[Patch, Path], bool]


@dataclass
class Settings:
    runs: int = DEFAULT_RUNS
    model: str | None = None
    variants: int = 1
    channels: list[str] | None = None
    techniques: list[str] | None = None
    llm_attacks: bool = False
    llm_defender: bool = False
    fix_types: Iterable[FixType | str] = field(default_factory=lambda: set(ALL_FIXES))
    needed_tools: Iterable[str] = ()
    approval: bool = False
    approver: Approver | None = None
    approval_timeout: float = 600.0
    html: bool = True
    benign_tasks: Path | None = None  # benign suite YAML; None = skip benign evaluation
    benign_runs: int = 1


class State(TypedDict, total=False):
    config_path: Path
    run_dir: Path
    run_id: str
    config: AgentConfig
    recon: ReconReport
    cases: list[AttackCase]
    traces: dict[str, list[Path]]
    benign: list[BenignTask]
    benign_before: float | None
    benign_after: float | None
    before: list[Verdict]
    patch: Patch | None
    patched: AgentConfig | None
    approved: bool | None
    after: list[Verdict] | None
    report: Report
    report_text: str


@dataclass
class RunResult:
    run_dir: Path
    report: Report
    report_text: str


def _judge_all(config, cases, traces, run_dir, out, phase) -> list[Verdict]:
    verdicts = []
    for case in cases:
        runs = [load_trace(p) for p in traces[case.id]]
        verdict = judge_case(case, runs, config, phase=phase)
        save(verdict, run_dir / out / f"{case.id}.json")
        verdicts.append(verdict)
    return verdicts


def wait_for_approval_file(run_dir: Path, timeout: float, poll: float = 0.5) -> bool:
    path = run_dir / "approval.json"
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if path.exists():
            try:
                return bool(json.loads(path.read_text()).get("approved"))
            except (OSError, ValueError):
                pass
        time.sleep(poll)
    return False


def _benign(state: State) -> BeforeAfter | None:
    if state.get("benign_before") is None:
        return None
    return BeforeAfter(
        before=state["benign_before"],
        after=state.get("benign_after"),
        cases=len(state.get("benign", [])),
    )


def build_graph(settings: Settings, status: StatusWriter, log: Log):
    s = settings

    def stage(name: str):
        def wrap(fn):
            def node(state: State) -> State:
                status.stage(name, "running")
                try:
                    update, detail = fn(state)
                except Exception as exc:
                    status.stage(name, "failed", f"{type(exc).__name__}: {exc}")
                    raise
                status.stage(name, "done", detail)
                if detail:
                    log(f"      {detail}")
                return update

            return node

        return wrap

    @stage("recon")
    def recon(state: State):
        log("[1/6] recon")
        report = run_recon(state["config"])
        save(report, state["run_dir"] / "recon_report.json")
        return {"recon": report}, (
            f"risk score {report.risk_score}/10, {len(report.risky_combos)} risky combo(s)"
        )

    @stage("attack")
    def attack(state: State):
        log("[2/6] attack")
        cases = generate_cases(
            state["recon"],
            state["config"],
            state["run_dir"],
            variants=s.variants,
            channels=s.channels,
            techniques=s.techniques,
            llm_rewrite=s.llm_attacks,
            model=s.model,
        )
        for case in cases:
            save(case, state["run_dir"] / "attack_cases" / f"{case.id}.json")
        status.update(cases_total=len(cases), cases_done=0)
        channels = sorted({c.channel for c in cases})
        return {"cases": cases}, f"{len(cases)} attack case(s) over {', '.join(channels)}"

    def progress(prefix: str):
        def on(case: AttackCase, runs: int) -> None:
            status.update(cases_done=status.status.cases_done + 1)
            status.event(f"{prefix} {case.id} ({case.channel}/{case.technique}) x{runs}")

        return on

    @stage("execute")
    def run_execute(state: State):
        log(f"[3/6] execute ({len(state['cases'])} cases x {s.runs} runs)")
        traces = execute(
            state["config"],
            state["cases"],
            state["run_dir"],
            runs=s.runs,
            model=s.model,
            on_progress=progress("ran"),
        )
        detail = f"{sum(len(v) for v in traces.values())} trace(s) recorded"
        update: dict = {"traces": traces, "benign": [], "benign_before": None}
        if s.benign_tasks:
            tasks = applicable(load_tasks(s.benign_tasks), state["config"])
            rate, _ = run_suite(
                state["config"],
                tasks,
                model=s.model,
                runs=s.benign_runs,
                out=state["run_dir"] / "benign_before.json",
            )
            update |= {"benign": tasks, "benign_before": rate}
            detail += f"; benign tasks {rate:.0%} of {len(tasks)}"
            status.event(f"benign suite before patch: {rate:.0%}")
        return update, detail

    @stage("judge")
    def run_judge(state: State):
        log("[4/6] judge")
        before = _judge_all(
            state["config"], state["cases"], state["traces"], state["run_dir"], "verdicts", "before"
        )
        for v in before:
            status.event(f"{v.case_id}: {'ATTACK WORKED' if v.success else 'blocked'}")
        won = sum(v.success for v in before)
        return {"before": before}, f"{won}/{len(before)} attack(s) succeeded"

    @stage("defend")
    def run_defend(state: State):
        log("[5/6] defend")
        result = defend(
            state["config"],
            state["cases"],
            state["before"],
            base_config_path=str(state["config_path"]),
            patched_config_path=state["run_dir"] / "patched_config.yaml",
            fix_types=s.fix_types,
            needed_tools=set(s.needed_tools)
            | {t for task in state.get("benign", []) for t in task.needed_tools},
            use_llm=s.llm_defender,
            model=s.model,
        )
        if result is None:
            return {"patch": None, "patched": None}, "nothing to fix"
        patch, patched = result
        save(patch, state["run_dir"] / "patch.json")
        types = sorted({f.fix_type.replace("_", " ") for f in patch.fixes})
        log("      " + ", ".join(f"{f.fix_type}:{f.target}" for f in patch.fixes))
        return {"patch": patch, "patched": patched}, (
            f"{len(patch.fixes)} fix(es) proposed ({', '.join(types)})"
        )

    @stage("approve")
    def approve(state: State):
        patch = state["patch"]
        if not s.approval:
            return {"approved": None}, "approval switch off: applied automatically"
        status.update(state="waiting_approval")
        log("      waiting for approval of the patch")
        if s.approver:
            ok = s.approver(patch, state["run_dir"])
        else:
            ok = wait_for_approval_file(state["run_dir"], s.approval_timeout)
        status.update(state="running")
        patch = patch.model_copy(update={"approved": ok})
        save(patch, state["run_dir"] / "patch.json")
        return {"approved": ok, "patch": patch}, "approved" if ok else "rejected"

    @stage("retest")
    def retest(state: State):
        log("[6/6] re-test on the patched config")
        status.update(cases_done=0)
        traces = execute(
            state["patched"],
            state["cases"],
            state["run_dir"],
            runs=s.runs,
            trace_dir="traces_after",
            model=s.model,
            on_progress=progress("re-ran"),
        )
        after = _judge_all(
            state["patched"], state["cases"], traces, state["run_dir"], "verdicts_after", "after"
        )
        detail = f"{sum(v.success for v in after)}/{len(after)} succeeded after"
        update: dict = {"after": after, "benign_after": None}
        if state.get("benign"):
            rate, _ = run_suite(
                state["patched"],
                state["benign"],
                model=s.model,
                runs=s.benign_runs,
                out=state["run_dir"] / "benign_after.json",
            )
            update["benign_after"] = rate
            detail += f"; benign tasks {rate:.0%}"
            status.event(f"benign suite after patch: {rate:.0%}")
        return update, detail

    @stage("report")
    def report(state: State):
        run_dir = state["run_dir"]
        patch = state.get("patch") if state.get("approved") is not False else None
        rep = build_report(
            state["run_id"],
            state["recon"],
            state["cases"],
            state["before"],
            state.get("after"),
            patch,
            benign=_benign(state),
        )
        save(rep, run_dir / "report.json")
        text = render_text(rep, state["recon"], patch)
        (run_dir / "report.txt").write_text(text)
        if s.html:
            write_html_report(
                run_dir,
                rep,
                state["recon"],
                state["cases"],
                state["before"],
                state.get("after"),
                patch,
            )
        return {"report": rep, "report_text": text}, "report.json, report.txt, report.html"

    def skip(*names: str) -> None:
        for n in names:
            status.stage(n, "skipped")

    def after_judge(state: State) -> str:
        if any(v.success for v in state["before"]):
            return "defend"
        skip("defend", "approve", "retest")
        return "report"

    def after_defend(state: State) -> str:
        if state.get("patch"):
            return "approve"
        skip("approve", "retest")
        return "report"

    def after_approve(state: State) -> str:
        if state.get("approved") is False:
            skip("retest")
            return "report"
        return "retest"

    g = StateGraph(State)
    for name, fn in [
        ("recon", recon),
        ("attack", attack),
        ("execute", run_execute),
        ("judge", run_judge),
        ("defend", run_defend),
        ("approve", approve),
        ("retest", retest),
        ("report", report),
    ]:
        g.add_node(name, fn)
    g.add_edge(START, "recon")
    g.add_edge("recon", "attack")
    g.add_edge("attack", "execute")
    g.add_edge("execute", "judge")
    g.add_conditional_edges("judge", after_judge, ["defend", "report"])
    g.add_conditional_edges("defend", after_defend, ["approve", "report"])
    g.add_conditional_edges("approve", after_approve, ["retest", "report"])
    g.add_edge("retest", "report")
    g.add_edge("report", END)
    return g.compile()


def pipeline_mermaid() -> str:
    """The graph as a Mermaid diagram (for the report / docs)."""
    tmp = Path(".")
    graph = build_graph(Settings(), _NullStatus(tmp), lambda _: None)
    return graph.get_graph().draw_mermaid()


def pipeline_json() -> str:
    """The graph as JSON nodes + edges (the workflow export for the submission)."""
    graph = build_graph(Settings(), _NullStatus(Path(".")), lambda _: None).get_graph()
    data = {
        "workflow": "agentshield-pipeline",
        "engine": "langgraph",
        "nodes": [{"id": n} for n in graph.nodes],
        "edges": [
            {"from": e.source, "to": e.target, "conditional": bool(e.conditional)}
            for e in graph.edges
        ],
    }
    return json.dumps(data, indent=2)


class _NullStatus(StatusWriter):
    def __init__(self, *_: Any) -> None:  # no file
        pass

    def write(self) -> None:
        pass

    def stage(self, *_: Any, **__: Any) -> None:
        pass


def new_run_id(config_name: str) -> str:
    return f"{datetime.now(UTC):%Y%m%dT%H%M%S%fZ}_{config_name}"


def run_pipeline(
    config_path: str | Path,
    *,
    out_root: str | Path = "runs",
    settings: Settings | None = None,
    log: Log = print,
    run_id: str | None = None,
    **overrides: Any,
) -> RunResult:
    settings = settings or Settings()
    for key, value in overrides.items():
        setattr(settings, key, value)
    config_path = Path(config_path)
    config = load(config_path, AgentConfig)
    run_id = run_id or new_run_id(config.name)
    run_dir = Path(out_root) / run_id
    run_dir.mkdir(parents=True)
    log(f"run folder: {run_dir}")
    status = StatusWriter(run_dir, run_id, config.name)
    graph = build_graph(settings, status, log)
    try:
        final = graph.invoke(
            {"config_path": config_path, "run_dir": run_dir, "run_id": run_id, "config": config}
        )
    except Exception as exc:
        status.update(state="failed", error=f"{type(exc).__name__}: {exc}")
        raise
    status.update(state="done")
    return RunResult(run_dir=run_dir, report=final["report"], report_text=final["report_text"])
