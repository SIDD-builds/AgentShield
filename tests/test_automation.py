"""The HTTP API the n8n workflow calls, and the workflow export itself."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parent.parent
WORKFLOW = ROOT / "automation" / "n8n" / "agentshield_workflow.json"


@pytest.fixture
def client(tmp_path, monkeypatch):
    import agentshield.api as api

    monkeypatch.setattr(api, "RUNS", tmp_path)
    return TestClient(api.app)


def test_health_and_configs(client):
    assert client.get("/health").json()["status"] == "ok"
    assert client.get("/configs").json() == [
        "demo_agent.yaml",
        "hardened_agent.yaml",
        "medium_agent.yaml",
    ]


def test_scan_returns_summary_and_report(client):
    r = client.post("/scan", json={"config": "demo_agent.yaml", "model": "scripted/naive"})
    assert r.status_code == 200
    body = r.json()
    assert body["attack_before"] == 1.0 and body["attack_after"] < 0.5
    assert body["leak_after"] == 0.0 and body["benign_after"] == 1.0
    assert client.get(body["report_path"]).status_code == 200


@pytest.mark.parametrize(
    "config,status",
    [("../pyproject.toml", 400), ("/etc/passwd", 400), ("nope.yaml", 404), ("x.txt", 400)],
)
def test_scan_only_accepts_configs_in_the_folder(client, config, status):
    assert client.post("/scan", json={"config": config}).status_code == status


def test_report_rejects_bad_run_ids(client):
    assert client.get("/runs/..%2F..%2Fetc/report").status_code in (400, 404)
    assert client.get("/runs/missing_run/report").status_code == 404


def test_n8n_workflow_export_is_consistent():
    wf = json.loads(WORKFLOW.read_text())
    names = {n["name"] for n in wf["nodes"]}
    assert len(names) == len(wf["nodes"])  # unique names
    for source, outputs in wf["connections"].items():
        assert source in names
        for branch in outputs["main"]:
            for link in branch:
                assert link["node"] in names
    types = {n["type"] for n in wf["nodes"]}
    for needed in ("webhook", "scheduleTrigger", "httpRequest", "if", "respondToWebhook"):
        assert f"n8n-nodes-base.{needed}" in types
    # the alert node ships disabled: nothing is emailed until SMTP is configured
    email = next(n for n in wf["nodes"] if n["type"] == "n8n-nodes-base.emailSend")
    assert email.get("disabled") is True
