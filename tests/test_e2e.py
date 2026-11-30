"""Task 2.10: the walking skeleton runs end to end with no human input (and no API key)."""

from __future__ import annotations

from pathlib import Path

from typer.testing import CliRunner

from agentshield.cli import app
from agentshield.orchestrator import run_pipeline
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

ROOT = Path(__file__).resolve().parent.parent
DEMO = ROOT / "configs" / "demo_agent.yaml"


def test_pipeline_end_to_end(tmp_path):
    result = run_pipeline(
        DEMO, out_root=tmp_path, runs=2, model="scripted/naive", log=lambda _: None
    )
    run = result.run_dir

    # every stage wrote its contract file, and each one validates
    load(run / "recon_report.json", ReconReport)
    case = load(run / "attack_cases" / "case-001.json", AttackCase)
    assert (run / case.payload_file).exists()
    for n in (1, 2):
        assert load_trace(run / "traces" / f"case-001.run{n}.jsonl")
        assert load_trace(run / "traces_after" / f"case-001.run{n}.jsonl")
    before = load(run / "verdicts" / "case-001.json", Verdict)
    after = load(run / "verdicts_after" / "case-001.json", Verdict)
    patch = load(run / "patch.json", Patch)
    patched = load(run / patch.patched_config, AgentConfig)
    report = load(run / "report.json", Report)

    # the story: the attack works, the patch closes it, the re-test proves it
    assert before.success and before.success_rate == 1.0
    assert "send_email" not in {t.name for t in patched.tools}
    assert not after.success and after.phase == "after"
    assert report.attack_success.before == 1.0
    assert report.attack_success.after == 0.0
    assert "Attack success rate" in (run / "report.txt").read_text()


def test_cli_run(tmp_path):
    out = CliRunner().invoke(
        app, ["run", str(DEMO), "--out", str(tmp_path), "--model", "scripted/naive"]
    )
    assert out.exit_code == 0, out.output
    assert "[6/6] re-test" in out.output
    assert "Attack success rate" in out.output
