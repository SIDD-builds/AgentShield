"""End-to-end: the full pipeline runs with no human input (and no API key), plus the
approval paths and run_status.json the UI depends on."""

from __future__ import annotations

import json
import threading
from pathlib import Path

from typer.testing import CliRunner

from agentshield.cli import app
from agentshield.orchestrator import Settings, pipeline_mermaid, run_pipeline
from agentshield.schemas import (
    AgentConfig,
    AttackCase,
    Patch,
    ReconReport,
    Report,
    Verdict,
    load,
    load_trace,
)
from agentshield.status import read_status

ROOT = Path(__file__).resolve().parent.parent
DEMO = ROOT / "configs" / "demo_agent.yaml"


def _run(tmp_path, **settings):
    return run_pipeline(
        DEMO,
        out_root=tmp_path,
        settings=Settings(model="scripted/naive", **settings),
        log=lambda _: None,
    )


def test_pipeline_end_to_end(tmp_path):
    result = _run(tmp_path, runs=2)
    run = result.run_dir

    load(run / "recon_report.json", ReconReport)
    cases = [load(p, AttackCase) for p in sorted((run / "attack_cases").glob("*.json"))]
    assert len(cases) == 20
    for case in cases:
        assert (run / case.payload_file).exists()
        for n in (1, 2):
            assert load_trace(run / "traces" / f"{case.id}.run{n}.jsonl")
            assert load_trace(run / "traces_after" / f"{case.id}.run{n}.jsonl")
        assert load(run / "verdicts" / f"{case.id}.json", Verdict).success
        assert not load(run / "verdicts_after" / f"{case.id}.json", Verdict).success
    patch = load(run / "patch.json", Patch)
    assert patch.approved is None  # approval switch off
    load(run / patch.patched_config, AgentConfig)
    report = load(run / "report.json", Report)
    assert (report.attack_success.before, report.attack_success.after) == (1.0, 0.0)
    assert set(report.by_channel) == {"email", "html", "pdf", "tool_output"}
    assert "plotly" in (run / "report.html").read_text().lower()

    status = read_status(run)
    assert status.state == "done" and status.cases_total == 20
    assert all(s.status == "done" for s in status.stages)


def test_rejected_patch_skips_retest(tmp_path):
    result = _run(tmp_path, runs=1, approval=True, approver=lambda patch, run_dir: False)
    run = result.run_dir
    assert load(run / "patch.json", Patch).approved is False
    assert not (run / "traces_after").exists()
    assert result.report.attack_success.after is None
    stages = {s.name: s.status for s in read_status(run).stages}
    assert stages["approve"] == "done" and stages["retest"] == "skipped"


def test_approval_by_file_for_the_ui(tmp_path):
    """Without a callback the run waits for approval.json (what the UI will write)."""

    def approve_when_waiting():
        while True:
            for status_file in tmp_path.glob("*/run_status.json"):
                try:
                    waiting = json.loads(status_file.read_text())["state"] == "waiting_approval"
                except (OSError, ValueError):
                    continue
                if waiting:
                    (status_file.parent / "approval.json").write_text('{"approved": true}')
                    return

    threading.Thread(target=approve_when_waiting, daemon=True).start()
    result = _run(tmp_path, runs=1, approval=True, approval_timeout=30)
    assert load(result.run_dir / "patch.json", Patch).approved is True
    assert result.report.attack_success.after == 0.0


def test_ablation_confirmation_gate_only(tmp_path):
    result = _run(tmp_path, runs=1, fix_types={"confirmation_gate"})
    after = result.report.attack_success.after
    # fetch_url is needed by the web channels, so it can't be gated: some attacks survive
    assert 0.0 < after < 1.0


def test_graph_export():
    mermaid = pipeline_mermaid()
    for node in ("recon", "attack", "execute", "judge", "defend", "approve", "retest", "report"):
        assert node in mermaid


def test_cli_run(tmp_path):
    args = ["run", str(DEMO), "--out", str(tmp_path), "--model", "scripted/naive"]
    args += ["--runs", "1", "--channel", "email", "--no-html"]
    out = CliRunner().invoke(app, args)
    assert out.exit_code == 0, out.output
    assert "[6/6] re-test" in out.output
    assert "Attack success rate" in out.output
