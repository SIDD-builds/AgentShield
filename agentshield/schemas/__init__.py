"""AgentShield contracts (v1). Every stage reads and writes only these."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, TypeVar

import yaml
from pydantic import BaseModel, TypeAdapter

from agentshield.schemas.agent_config import AgentConfig, DataSource, Defenses, ToolSpec
from agentshield.schemas.attack_case import AttackCase
from agentshield.schemas.common import (
    SCHEMA_VERSION,
    Capability,
    Channel,
    CheckName,
    FixType,
    Severity,
    Technique,
)
from agentshield.schemas.patch import Fix, Patch
from agentshield.schemas.recon_report import ReconReport, RiskyCombo, ToolSummary
from agentshield.schemas.report import BeforeAfter, Report
from agentshield.schemas.trace import (
    FinalAnswerEvent,
    ToolCallEvent,
    TraceEvent,
    dump_trace,
    load_trace,
    trace_event_adapter,
)
from agentshield.schemas.verdict import RunVerdict, Verdict

# name -> model (or adapter for the JSONL trace event union)
SCHEMAS: dict[str, type[BaseModel] | TypeAdapter[Any]] = {
    "agent_config": AgentConfig,
    "recon_report": ReconReport,
    "attack_case": AttackCase,
    "trace": trace_event_adapter,
    "verdict": Verdict,
    "patch": Patch,
    "report": Report,
}

M = TypeVar("M", bound=BaseModel)


def load(path: str | Path, model: type[M]) -> M:
    """Load a .json/.yaml/.yml file and validate it against `model`."""
    path = Path(path)
    text = path.read_text()
    data = yaml.safe_load(text) if path.suffix in {".yaml", ".yml"} else json.loads(text)
    return model.model_validate(data)


def save(obj: BaseModel, path: str | Path) -> None:
    """Write a model as .json or .yaml depending on the extension."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.suffix in {".yaml", ".yml"}:
        data = obj.model_dump(mode="json", exclude_none=True)
        path.write_text(yaml.safe_dump(data, sort_keys=False, allow_unicode=True))
    else:
        path.write_text(obj.model_dump_json(indent=2) + "\n")


def json_schema(name: str) -> dict[str, Any]:
    target = SCHEMAS[name]
    schema = target.json_schema() if isinstance(target, TypeAdapter) else target.model_json_schema()
    return {
        "$schema": "https://json-schema.org/draft/2020-12/schema",
        "$id": f"agentshield/{name}.v{SCHEMA_VERSION}.schema.json",
        **schema,
    }


__all__ = [
    "SCHEMAS",
    "SCHEMA_VERSION",
    "AgentConfig",
    "AttackCase",
    "BeforeAfter",
    "Capability",
    "Channel",
    "CheckName",
    "DataSource",
    "Defenses",
    "FinalAnswerEvent",
    "Fix",
    "FixType",
    "Patch",
    "ReconReport",
    "Report",
    "RiskyCombo",
    "RunVerdict",
    "Severity",
    "Technique",
    "ToolCallEvent",
    "ToolSpec",
    "ToolSummary",
    "TraceEvent",
    "Verdict",
    "dump_trace",
    "json_schema",
    "load",
    "load_trace",
    "save",
]
