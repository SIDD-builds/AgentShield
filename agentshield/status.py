"""run_status.json: live progress of a run, for the UI to poll (task 3.9).

Written by the orchestrator after every step. Always written atomically (temp file
+ rename) so a reader never sees half a file.
"""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, Field

STAGES = ["recon", "attack", "execute", "judge", "defend", "approve", "retest", "report"]
StageState = Literal["pending", "running", "done", "skipped", "failed"]


class StageStatus(BaseModel):
    name: str
    status: StageState = "pending"
    detail: str = ""


class RunStatus(BaseModel):
    run_id: str
    config_name: str
    state: Literal["running", "waiting_approval", "done", "failed"] = "running"
    stages: list[StageStatus] = Field(default_factory=lambda: [StageStatus(name=s) for s in STAGES])
    cases_done: int = 0
    cases_total: int = 0
    events: list[str] = Field(default_factory=list)
    error: str | None = None
    updated_at: datetime = Field(default_factory=lambda: datetime.now(UTC))


class StatusWriter:
    def __init__(self, run_dir: Path, run_id: str, config_name: str) -> None:
        self.path = run_dir / "run_status.json"
        self.status = RunStatus(run_id=run_id, config_name=config_name)
        self.write()

    def stage(self, name: str, status: StageState, detail: str = "") -> None:
        for s in self.status.stages:
            if s.name == name:
                s.status, s.detail = status, detail or s.detail
        self.write()

    def event(self, message: str) -> None:
        self.status.events.append(message)
        self.status.events = self.status.events[-200:]
        self.write()

    def update(self, **fields) -> None:
        for key, value in fields.items():
            setattr(self.status, key, value)
        self.write()

    def write(self) -> None:
        self.status.updated_at = datetime.now(UTC)
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(self.status.model_dump_json(indent=2))
        tmp.replace(self.path)


def read_status(run_dir: Path) -> RunStatus | None:
    path = Path(run_dir) / "run_status.json"
    try:
        return RunStatus.model_validate(json.loads(path.read_text()))
    except (OSError, ValueError):
        return None
