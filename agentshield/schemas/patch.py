"""patch: the fixes Defend applied. Read by Execute (re-test) and Report."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field

from agentshield.schemas.common import CaseId, Contract, FixType


class Fix(BaseModel):
    model_config = ConfigDict(extra="forbid", use_enum_values=True)

    fix_type: FixType
    target: str = Field(description="Tool name, or 'system_prompt' / 'data_sources'.")
    reason: str
    addresses_cases: list[CaseId] = Field(default_factory=list)


class Patch(Contract):
    config_name: str
    base_config: str = Field(description="Path of the config that was patched.")
    patched_config: str = Field(description="Path of the written patched_config.yaml.")
    fixes: list[Fix] = Field(min_length=1)
    config_diff: str = Field(
        min_length=1, description="Unified diff of base_config -> patched_config."
    )
    approved: bool | None = Field(
        default=None, description="None = approval switch off; True/False = human decision."
    )
