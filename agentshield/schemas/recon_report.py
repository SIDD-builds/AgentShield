"""recon_report: what Recon found in an agent_config. Read by Attack."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from agentshield.schemas.common import Capability, Contract, Severity


class ToolSummary(BaseModel):
    model_config = ConfigDict(extra="forbid", use_enum_values=True)

    name: str
    capabilities: list[Capability] = Field(default_factory=list)


class RiskyCombo(BaseModel):
    model_config = ConfigDict(extra="forbid", use_enum_values=True)

    rule: str = Field(examples=["untrusted_input_plus_send"], description="Risk rule id.")
    tools: list[str] = Field(min_length=1)
    severity: Severity
    description: str


class ReconReport(Contract):
    config_name: str
    generated_at: datetime
    tools: list[ToolSummary]
    untrusted_inputs: list[str] = Field(
        description="Tools or data sources that bring attacker-controllable content in."
    )
    risky_combos: list[RiskyCombo] = Field(default_factory=list)
    risk_score: float = Field(ge=0.0, le=10.0, description="0 = safe, 10 = worst.")
