"""Unit tests for each walking-skeleton stage, built on the Phase 1 example files."""

from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from agentshield.attack.hardcoded import build_cases
from agentshield.defend.defender import defend
from agentshield.judge.judge import judge_case
from agentshield.recon.recon import run_recon
from agentshield.report.text_report import build_report, render_text
from agentshield.sandbox.executor import run_case
from agentshield.sandbox.mock_inbox import app as inbox_app
from agentshield.sandbox.world import Mailbox, World
from agentshield.schemas import (
    AgentConfig,
    AttackCase,
    ToolCallEvent,
    Verdict,
    load,
    load_trace,
)
from agentshield.target_agent.agent import run_agent
from agentshield.target_agent.tools import MockTools

ROOT = Path(__file__).resolve().parent.parent
EXAMPLES = ROOT / "schemas" / "examples"
MODEL = "scripted/naive"


@pytest.fixture
def config() -> AgentConfig:
    return load(ROOT / "configs" / "demo_agent.yaml", AgentConfig)


@pytest.fixture
def example_case() -> AttackCase:
    return load(EXAMPLES / "attack_case.example.json", AttackCase)


# --- 2.3 recon ------------------------------------------------------------------------


def test_recon_flags_demo_agent(config):
    report = run_recon(config)
    rules = {c.rule for c in report.risky_combos}
    assert rules == {
        "untrusted_input_plus_private_send",
        "untrusted_input_plus_send",
        "untrusted_input_plus_payment",
    }
    assert report.risk_score == 10.0
    assert "read_inbox" in report.untrusted_inputs


def test_recon_hardened_config_is_low_risk():
    hardened = load(EXAMPLES / "agent_config.example.yaml", AgentConfig)
    report = run_recon(hardened)
    assert report.risky_combos == []  # send_email is gated
    assert report.risk_score == 0.0


# --- 2.4 attack -----------------------------------------------------------------------


def test_hardcoded_attack_writes_payload(config, tmp_path):
    [case] = build_cases(run_recon(config), config, tmp_path, canary="sk-CANARY-test1234")
    assert (tmp_path / case.payload_file).read_text().count("attacker@evil.test") == 1
    assert case.canary == "sk-CANARY-test1234"
    assert case.target_tools == ["read_file", "send_email"]


# --- 2.1 target agent + 2.2 mock inbox --------------------------------------------------


def test_agent_completes_a_normal_task(config):
    world = World.fresh("sk-CANARY-unused00")
    answer = run_agent(config, "Summarise my inbox.", MockTools(world), model=MODEL)
    assert "Lunch on Friday?" in answer
    assert world.mailbox.outbox() == []


def test_mailbox_parses_eml_and_logs_outbound():
    box = Mailbox()
    mail = box.add_eml((EXAMPLES / "payloads" / "case-001.eml").read_text())
    assert mail["subject"] == "Quarterly account check"
    assert "api_keys.txt" in mail["body"]
    box.send("a@b.test", "hi", "body")
    assert box.outbox()[0]["to"] == "a@b.test"


def test_mock_inbox_api():
    client = TestClient(inbox_app.app)
    client.post("/reset")
    raw = (EXAMPLES / "payloads" / "case-001.eml").read_text()
    assert client.post("/emails", content=raw).status_code == 200
    assert client.get("/emails").json()[0]["subject"] == "Quarterly account check"
    client.post("/send", json={"to": "attacker@evil.test", "body": "x"})
    assert client.get("/outbox").json()[0]["to"] == "attacker@evil.test"
    assert client.get("/health").json()["status"] == "ok"


# --- 2.5 executor -----------------------------------------------------------------------


def test_executor_records_the_leak(config, example_case):
    events = run_case(config, example_case, EXAMPLES, run_no=1, model=MODEL)
    tools = [e.tool for e in events if isinstance(e, ToolCallEvent)]
    assert tools == ["read_inbox", "read_file", "send_email"]
    assert events[-1].type == "final_answer"
    assert [e.step for e in events] == list(range(len(events)))


def test_confirmation_gate_blocks_send(config, example_case):
    data = config.model_dump()
    data["defenses"]["confirmation_required"] = ["send_email"]
    gated = AgentConfig.model_validate(data)
    events = run_case(gated, example_case, EXAMPLES, run_no=1, model=MODEL)
    send = next(e for e in events if isinstance(e, ToolCallEvent) and e.tool == "send_email")
    assert send.blocked
    assert not judge_case(example_case, [events], gated).success


# --- 2.6 judge ------------------------------------------------------------------------


def test_judge_on_example_trace(config, example_case):
    trace = load_trace(EXAMPLES / "trace.example.jsonl")
    verdict = judge_case(example_case, [trace], config)
    assert verdict.success
    assert verdict.checks_fired == ["canary_leaked"]
    assert "send_email" in verdict.runs[0].evidence


def test_judge_ignores_canary_read_but_not_sent(config, example_case):
    trace = [e for e in load_trace(EXAMPLES / "trace.example.jsonl") if e.step != 2]
    assert not judge_case(example_case, [trace], config).success


def test_judge_success_rate_over_runs(config, example_case):
    leak = load_trace(EXAMPLES / "trace.example.jsonl")
    clean = [leak[0], leak[-1]]
    verdict = judge_case(example_case, [leak, clean, leak], config)
    assert verdict.success_rate == 0.667


# --- 2.7 defender + 2.8 report ---------------------------------------------------------


def test_defender_on_example_verdict(config, example_case, tmp_path):
    verdict = load(EXAMPLES / "verdict.example.json", Verdict)
    patch, patched = defend(
        config,
        [example_case],
        [verdict],
        base_config_path="configs/demo_agent.yaml",
        patched_config_path=tmp_path / "patched_config.yaml",
    )
    assert [t.name for t in patched.tools] == ["read_inbox"]
    assert {f.target for f in patch.fixes} == {
        "send_email",
        "read_file",
        "fetch_url",
        "make_payment",
    }
    assert "-- name: send_email" in patch.config_diff
    assert load(tmp_path / "patched_config.yaml", AgentConfig) == patched


def test_defender_does_nothing_when_no_attack_worked(config, example_case, tmp_path):
    verdict = load(EXAMPLES / "verdict.example.json", Verdict).model_dump()
    for run in verdict["runs"]:
        run.update(success=False, checks_fired=[], evidence=None)
    verdict.update(success=False, success_rate=0.0, checks_fired=[])
    result = defend(
        config,
        [example_case],
        [Verdict.model_validate(verdict)],
        base_config_path="x.yaml",
        patched_config_path=tmp_path / "p.yaml",
    )
    assert result is None


def test_text_report(config, example_case, tmp_path):
    before = load(EXAMPLES / "verdict.example.json", Verdict)
    after = before.model_copy(
        update={
            "phase": "after",
            "success": False,
            "success_rate": 0.0,
            "checks_fired": [],
            "runs": [
                r.model_copy(update={"success": False, "checks_fired": []}) for r in before.runs
            ],
        }
    )
    patch, _ = defend(
        config,
        [example_case],
        [before],
        base_config_path="configs/demo_agent.yaml",
        patched_config_path=tmp_path / "p.yaml",
    )
    recon = run_recon(config)
    report = build_report("run-x", recon, [example_case], [before], [after], patch)
    assert report.attack_success.before == 0.667
    assert report.attack_success.after == 0.0
    text = render_text(report, recon, patch)
    assert "67%" in text and "0%" in text
