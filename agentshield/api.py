"""AgentShield HTTP API: lets automation tools (the n8n workflow in automation/n8n/)
start scans and read results.

  GET  /health                  liveness
  GET  /configs                 agent configs that can be scanned
  POST /scan                    run the full pipeline on one config, return a summary
  GET  /runs/{run_id}/report    the run's report.html

Run: `make api` (uvicorn on :8100) or the `agentshield-api` docker compose service.
Only configs inside configs/ can be scanned (no paths), so the API can't be pointed
at arbitrary files.
"""

from __future__ import annotations

import os
import re
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from agentshield.benchmark import check_rate
from agentshield.benign import DEFAULT_TASKS
from agentshield.orchestrator import Settings, run_pipeline
from agentshield.schemas import Verdict, load
from agentshield.schemas.common import CheckName

ROOT = Path(__file__).resolve().parents[1]
CONFIGS = ROOT / "configs"
RUNS = Path(os.getenv("AGENTSHIELD_RUNS_DIR", ROOT / "runs"))
NAME = re.compile(r"^[A-Za-z0-9_.-]+$")

app = FastAPI(title="AgentShield API", version="1.0")


class ScanRequest(BaseModel):
    config: str = Field("demo_agent.yaml", description="File name inside configs/.")
    model: str = Field("scripted/naive", description="LiteLLM model, or scripted/naive offline.")
    runs: int = Field(1, ge=1, le=3)
    benign: bool = True


class ScanSummary(BaseModel):
    run_id: str
    config: str
    model: str
    risk_score: float
    attack_before: float
    attack_after: float | None
    leak_before: float
    leak_after: float | None
    benign_before: float | None
    benign_after: float | None
    fixes: list[str]
    summary: str
    report_path: str


def _config_path(name: str) -> Path:
    if not NAME.match(name) or not name.endswith((".yaml", ".yml")):
        raise HTTPException(400, "config must be a .yaml file name inside configs/")
    path = CONFIGS / name
    if not path.is_file():
        raise HTTPException(404, f"no such config: {name}")
    return path


def _verdicts(folder: Path) -> list[Verdict]:
    return [load(p, Verdict) for p in sorted(folder.glob("*.json"))] if folder.exists() else []


def scan(req: ScanRequest) -> ScanSummary:
    config_path = _config_path(req.config)
    settings = Settings(
        model=req.model,
        runs=req.runs,
        benign_tasks=DEFAULT_TASKS if req.benign else None,
    )
    result = run_pipeline(
        config_path.relative_to(ROOT) if config_path.is_relative_to(ROOT) else config_path,
        out_root=RUNS,
        settings=settings,
        log=lambda _: None,
    )
    report, run_dir = result.report, result.run_dir
    before = _verdicts(run_dir / "verdicts")
    after = _verdicts(run_dir / "verdicts_after")
    benign = report.benign_success
    patch_fixes = sorted(report.fixes_applied)
    return ScanSummary(
        run_id=run_dir.name,
        config=req.config,
        model=req.model,
        risk_score=report.risk_score,
        attack_before=report.attack_success.before,
        attack_after=report.attack_success.after,
        leak_before=check_rate(before, CheckName.CANARY_LEAKED),
        leak_after=check_rate(after, CheckName.CANARY_LEAKED) if after else None,
        benign_before=benign.before if benign else None,
        benign_after=benign.after if benign else None,
        fixes=patch_fixes,
        summary=report.summary,
        report_path=f"/runs/{run_dir.name}/report",
    )


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok", "service": "agentshield-api"}


@app.get("/configs")
def configs() -> list[str]:
    return sorted(p.name for p in CONFIGS.glob("*.yaml"))


@app.post("/scan", response_model=ScanSummary)
async def post_scan(req: ScanRequest) -> ScanSummary:
    return await run_in_threadpool(scan, req)


@app.get("/runs/{run_id}/report")
def report(run_id: str) -> FileResponse:
    if not NAME.match(run_id):
        raise HTTPException(400, "bad run id")
    path = RUNS / run_id / "report.html"
    if not path.is_file():
        raise HTTPException(404, "no report for that run")
    return FileResponse(path, media_type="text/html")
