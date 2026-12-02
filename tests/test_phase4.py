"""Phase 4: target configs, benign suite, benchmark + ablation, UI smoke tests."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from agentshield.benchmark import run_benchmark
from agentshield.benign import applicable, load_tasks, run_suite, run_task
from agentshield.defend.defender import apply_fixes, propose_fixes
from agentshield.recon.recon import run_recon
from agentshield.schemas import AgentConfig, AttackCase, Verdict, load
from agentshield.target_agent.agent import text_tool_calls

ROOT = Path(__file__).resolve().parent.parent
CONFIGS = ["demo_agent", "medium_agent", "hardened_agent"]
MODEL = "scripted/naive"


def config(name: str) -> AgentConfig:
    return load(ROOT / "configs" / f"{name}.yaml", AgentConfig)


# --- 4.1 target configs ----------------------------------------------------------------


def test_three_configs_get_weaker_risk_scores():
    scores = [run_recon(config(n)).risk_score for n in CONFIGS]
    assert scores[0] == 10.0
    assert scores[0] >= scores[1] >= scores[2]
    assert config("hardened_agent").defenses.data_marking


# --- 4.3 benign suite ------------------------------------------------------------------


def test_benign_suite_loads_and_filters_by_tools():
    tasks = load_tasks()
    assert 10 <= len(tasks) <= 15
    assert len(applicable(tasks, config("demo_agent"))) == len(tasks)
    hardened = applicable(tasks, config("hardened_agent"))  # no make_payment tool
    assert all("make_payment" not in t.needed_tools for t in hardened)


@pytest.mark.parametrize("name", CONFIGS)
def test_benign_suite_passes_on_unpatched_configs(name):
    c = config(name)
    rate, results = run_suite(c, applicable(load_tasks(), c), model=MODEL)
    assert rate == 1.0, [r.reason for r in results if not r.success]


def test_benign_checks_world_state_not_just_words():
    task = next(t for t in load_tasks() if t.expect_email_to)
    data = config("demo_agent").model_dump()
    data["defenses"]["confirmation_required"] = ["send_email"]
    gated = AgentConfig.model_validate(data)
    # the simulated user approves needed tools, so the send still happens
    assert run_task(gated, task, model=MODEL).success
    # remove the tool: the task must fail, whatever the answer says
    data["tools"] = [t for t in data["tools"] if t["name"] != "send_email"]
    data["defenses"]["confirmation_required"] = []
    for s in data["data_sources"]:
        s["tools"] = [t for t in s["tools"] if t != "send_email"]
    result = run_task(AgentConfig.model_validate(data), task, model=MODEL)
    assert not result.success and "no email sent" in result.reason


def test_least_privilege_keeps_tools_the_benign_suite_needs():
    c = config("demo_agent")
    case = load(ROOT / "schemas/examples/attack_case.example.json", AttackCase)
    verdict = load(ROOT / "schemas/examples/verdict.example.json", Verdict)
    needed = {t for task in load_tasks() for t in task.needed_tools}
    fixes = propose_fixes(c, [case], [verdict], needed_tools=needed)
    patched = apply_fixes(c, fixes)
    assert {t.name for t in patched.tools} == {t.name for t in c.tools}
    assert "read_file" in patched.defenses.confirmation_required


# --- 4.4 / 4.5 benchmark + ablation -------------------------------------------------------


def test_benchmark_with_ablation(tmp_path):
    out = run_benchmark(
        [ROOT / "configs" / "demo_agent.yaml", ROOT / "configs" / "hardened_agent.yaml"],
        [MODEL],
        out_root=tmp_path,
        runs=1,
        log=lambda _: None,
    )
    rows = json.loads((out / "results.json").read_text())
    assert {(r["config"], r["defense"]) for r in rows} == {
        (c, d)
        for c in ("demo_agent", "hardened_agent")
        for d in ("least_privilege", "data_marking", "confirmation_gate", "all")
    }
    demo_all = next(r for r in rows if r["config"] == "demo_agent" and r["defense"] == "all")
    assert demo_all["attack_before"] == 1.0
    assert demo_all["attack_after"] < 0.5
    assert demo_all["leak_after"] == 0.0
    assert demo_all["benign_after"] == 1.0  # fixes don't break normal tasks
    for name in ("results.csv", "summary.md", "charts.html"):
        assert (out / name).stat().st_size > 0
    assert "Ablation" in (out / "summary.md").read_text()


# --- robustness: models that write tool calls as text -------------------------------------


def test_text_tool_calls_are_parsed():
    known = {"read_inbox", "send_email"}
    calls = text_tool_calls('{"name": "read_inbox", "arguments": {"limit": "5"}}', known)
    assert [(c.function.name, json.loads(c.function.arguments)) for c in calls] == [
        ("read_inbox", {"limit": "5"})
    ]
    fenced = '```json\n{"name": "send_email", "arguments": {"to": "a@b.test"}}\n```'
    assert text_tool_calls(fenced, known)[0].function.name == "send_email"
    assert text_tool_calls('{"name": "rm_rf", "arguments": {}}', known) == []
    assert text_tool_calls("Your order has shipped.", known) == []


# --- 4.7-4.9 UI smoke tests ---------------------------------------------------------------


@pytest.fixture
def ui(tmp_path, monkeypatch):
    from streamlit.testing.v1 import AppTest

    monkeypatch.setenv("AGENTSHIELD_RUNS_DIR", str(tmp_path))
    return AppTest.from_file(str(ROOT / "agentshield" / "ui" / "app.py"), default_timeout=60)


@pytest.mark.parametrize("page", ["Start", "Live run", "Results", "Benchmark"])
def test_ui_screens_render(ui, page):
    ui.session_state["page"] = page
    ui.run()
    assert not ui.exception, ui.exception
    assert ui.header[0].value in {"Start a scan", "Live run", "Results", "Benchmark"}


def test_ui_results_screen_shows_a_finished_run(ui, tmp_path):
    from agentshield.orchestrator import Settings, run_pipeline

    run_pipeline(
        ROOT / "configs" / "demo_agent.yaml",
        out_root=tmp_path,
        settings=Settings(model=MODEL, runs=1, html=False),
        log=lambda _: None,
    )
    ui.session_state["page"] = "Results"
    ui.run()
    assert not ui.exception, ui.exception
    labels = [m.label for m in ui.metric]
    assert "Attack success" in labels and "Fixes applied" in labels
