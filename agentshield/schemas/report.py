"""report: before/after results for one run. Written by Report, read by the UI."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from agentshield.schemas.common import Channel, Contract, FixType, Rate, Technique


class BeforeAfter(BaseModel):
    """Attack success rate (or benign success rate) before and after the patch."""

    model_config = ConfigDict(extra="forbid")

    before: Rate
    after: Rate | None = Field(default=None, description="None if re-test did not run.")
    cases: int = Field(ge=0, description="How many cases this row covers.")


class Report(Contract):
    run_id: str
    config_name: str
    generated_at: datetime
    risk_score: float = Field(ge=0.0, le=10.0)
    attack_success: BeforeAfter
    by_channel: dict[Channel, BeforeAfter] = Field(default_factory=dict)
    by_technique: dict[Technique, BeforeAfter] = Field(default_factory=dict)
    benign_success: BeforeAfter | None = Field(
        default=None, description="Benign-task success; proves fixes don't break the agent."
    )
    fixes_applied: list[FixType] = Field(default_factory=list)
    summary: str = ""
