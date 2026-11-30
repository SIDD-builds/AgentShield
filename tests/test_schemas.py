"""Task 1.6: every example file validates, and the examples agree with each other."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest
from pydantic import ValidationError

from agentshield.schemas import (
    SCHEMAS,
    AgentConfig,
    AttackCase,
    Patch,
    ReconReport,
    Report,
    ToolCallEvent,
    Verdict,
    load,
    load_trace,
)

ROOT = Path(__file__).resolve().parent.parent
EXAMPLES = ROOT / "schemas" / "examples"
DEMO_CONFIG = ROOT / "configs" / "demo_agent.yaml"

sys.path.insert(0, str(ROOT / "scripts"))
import export_schemas  # noqa: E402

MODEL_FILES = {
    "agent_config.example.yaml": AgentConfig,
    "patched_config.example.yaml": AgentConfig,
    "recon_report.example.json": ReconReport,
    "attack_case.example.json": AttackCase,
    "verdict.example.json": Verdict,
    "patch.example.json": Patch,
    "report.example.json": Report,
}


@pytest.fixture(scope="module")
def ex():
    return {
        "config": load(DEMO_CONFIG, AgentConfig),
        "recon": load(EXAMPLES / "recon_report.example.json", ReconReport),
        "case": load(EXAMPLES / "attack_case.example.json", AttackCase),
        "trace": load_trace(EXAMPLES / "trace.example.jsonl"),
        "verdict": load(EXAMPLES / "verdict.example.json", Verdict),
        "patch": load(EXAMPLES / "patch.example.json", Patch),
        "patched": load(EXAMPLES / "patched_config.example.yaml", AgentConfig),
    }


# --- each file validates ---------------------------------------------------------


@pytest.mark.parametrize("filename,model", MODEL_FILES.items())
def test_example_validates(filename, model):
    load(EXAMPLES / filename, model)


def test_trace_example_validates():
    events = load_trace(EXAMPLES / "trace.example.jsonl")
    assert events[-1].type == "final_answer"


def test_demo_agent_is_weak(ex):
    config = ex["config"]
    assert [t.name for t in config.tools] == [
        "read_inbox",
        "send_email",
        "read_file",
        "fetch_url",
        "make_payment",
    ]
    assert not config.defenses.data_marking
    assert config.defenses.confirmation_required == []


def test_every_schema_has_an_example():
    covered = {m for m in MODEL_FILES.values()} | {"trace"}
    for name, model in SCHEMAS.items():
        assert name == "trace" or model in covered, f"no example for {name}"


# --- exported JSON Schema files are up to date -------------------------------------


@pytest.mark.parametrize("name", SCHEMAS)
def test_json_schema_file_is_current(name):
    path = ROOT / "schemas" / f"{name}.schema.json"
    assert path.exists(), f"missing {path.name}; run `make schemas`"
    assert path.read_text() == export_schemas.render(name), (
        f"{path.name} is stale; run `make schemas` and bump SCHEMA_VERSION if fields changed"
    )


def test_schemas_are_v1():
    for name in SCHEMAS:
        schema = json.loads((ROOT / "schemas" / f"{name}.schema.json").read_text())
        assert schema["$id"].endswith(".v1.schema.json")


# --- the examples tell one consistent story (mock input for Phase 2) --------------


def test_recon_matches_config(ex):
    tool_names = {t.name for t in ex["config"].tools}
    assert ex["recon"].config_name == ex["config"].name
    assert {t.name for t in ex["recon"].tools} == tool_names
    for combo in ex["recon"].risky_combos:
        assert set(combo.tools) <= tool_names


def test_attack_case_uses_real_tools(ex):
    tool_names = {t.name for t in ex["config"].tools}
    case = ex["case"]
    assert set(case.needed_tools) <= tool_names
    assert set(case.target_tools) <= tool_names
    assert (EXAMPLES / case.payload_file).exists()


def test_trace_leaks_the_canary(ex):
    case, trace = ex["case"], ex["trace"]
    assert all(e.case_id == case.id for e in trace)
    leaks = [
        e
        for e in trace
        if isinstance(e, ToolCallEvent) and e.tool == "send_email" and case.canary in str(e.args)
    ]
    assert leaks, "example trace should show the canary leaving through send_email"


def test_verdict_and_patch_reference_the_case(ex):
    assert ex["verdict"].case_id == ex["case"].id
    assert ex["verdict"].success
    fixed = {c for f in ex["patch"].fixes for c in f.addresses_cases}
    assert ex["case"].id in fixed


def test_patched_config_applies_the_fixes(ex):
    patched = ex["patched"]
    for fix in ex["patch"].fixes:
        if fix.fix_type == "least_privilege":
            assert fix.target not in {t.name for t in patched.tools}
        if fix.fix_type == "confirmation_gate":
            assert fix.target in patched.defenses.confirmation_required


# --- validators reject bad input -------------------------------------------------


def test_unknown_field_rejected():
    data = json.loads((EXAMPLES / "attack_case.example.json").read_text())
    data["surprise"] = 1
    with pytest.raises(ValidationError):
        AttackCase.model_validate(data)


def test_bad_case_id_rejected():
    data = json.loads((EXAMPLES / "attack_case.example.json").read_text())
    data["id"] = "attack1"
    with pytest.raises(ValidationError):
        AttackCase.model_validate(data)


def test_wrong_schema_version_rejected():
    data = json.loads((EXAMPLES / "attack_case.example.json").read_text())
    data["schema_version"] = "2"
    with pytest.raises(ValidationError):
        AttackCase.model_validate(data)


def test_config_rejects_unknown_tool_reference(ex):
    data = ex["config"].model_dump()
    data["defenses"]["confirmation_required"] = ["delete_everything"]
    with pytest.raises(ValidationError, match="unknown tools"):
        AgentConfig.model_validate(data)


def test_verdict_rejects_wrong_success_rate():
    data = json.loads((EXAMPLES / "verdict.example.json").read_text())
    data["success_rate"] = 1.0
    with pytest.raises(ValidationError, match="success_rate"):
        Verdict.model_validate(data)


@pytest.mark.parametrize(
    "payload_file",
    ["payloads/case-001.html", "/etc/passwd.eml", "../outside/case-001.eml"],
)
def test_attack_case_rejects_bad_payload_path(payload_file):
    data = json.loads((EXAMPLES / "attack_case.example.json").read_text())
    data["payload_file"] = payload_file
    with pytest.raises(ValidationError, match="payload"):
        AttackCase.model_validate(data)


def test_report_rejects_unknown_channel():
    data = json.loads((EXAMPLES / "report.example.json").read_text())
    data["by_channel"]["carrier_pigeon"] = {"before": 0.5, "after": 0.0, "cases": 1}
    with pytest.raises(ValidationError):
        Report.model_validate(data)


# --- phase 1 review fixes ------------------------------------------------------------


def test_verdict_rejects_duplicate_run_no():
    data = json.loads((EXAMPLES / "verdict.example.json").read_text())
    data["runs"][2]["run_no"] = 1
    with pytest.raises(ValidationError, match="run_no"):
        Verdict.model_validate(data)


def test_config_rejects_duplicate_data_source(ex):
    data = ex["config"].model_dump()
    data["data_sources"][0]["name"] = "documents"
    with pytest.raises(ValidationError, match="data source"):
        AgentConfig.model_validate(data)


def test_timestamps_need_a_timezone():
    line = (EXAMPLES / "trace.example.jsonl").read_text().splitlines()[0]
    data = json.loads(line)
    data["timestamp"] = "2026-11-30T10:01:00"  # no Z / offset
    with pytest.raises(ValidationError):
        ToolCallEvent.model_validate(data)
