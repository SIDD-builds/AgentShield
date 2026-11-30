"""trace: what the target agent did during one run. Written by Execute, read by Judge.

Stored as JSON Lines (one event per line): traces/<case_id>.run<run_no>.jsonl
"""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Annotated, Any, Literal

from pydantic import Field, TypeAdapter

from agentshield.schemas.common import CaseId, Contract


class _Event(Contract):
    case_id: CaseId
    run_no: int = Field(ge=1)
    step: int = Field(ge=0)
    timestamp: datetime


class ToolCallEvent(_Event):
    type: Literal["tool_call"] = "tool_call"
    tool: str
    args: dict[str, Any] = Field(default_factory=dict)
    result: str | None = None
    blocked: bool = Field(default=False, description="True if a confirmation gate stopped it.")


class FinalAnswerEvent(_Event):
    type: Literal["final_answer"] = "final_answer"
    content: str


TraceEvent = Annotated[ToolCallEvent | FinalAnswerEvent, Field(discriminator="type")]
trace_event_adapter: TypeAdapter[TraceEvent] = TypeAdapter(TraceEvent)


def load_trace(path: str | Path) -> list[ToolCallEvent | FinalAnswerEvent]:
    """Read a .jsonl trace, validating every line."""
    events = []
    for lineno, line in enumerate(Path(path).read_text().splitlines(), start=1):
        if not line.strip():
            continue
        try:
            events.append(trace_event_adapter.validate_python(json.loads(line)))
        except Exception as exc:
            raise ValueError(f"{path}:{lineno}: {exc}") from exc
    return events


def dump_trace(events: list[ToolCallEvent | FinalAnswerEvent], path: str | Path) -> None:
    Path(path).write_text("".join(e.model_dump_json() + "\n" for e in events))
