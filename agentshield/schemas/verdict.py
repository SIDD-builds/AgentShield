"""verdict: Judge's decision for one attack case over all its runs. Read by Defend, Report."""

from __future__ import annotations

import math
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from agentshield.schemas.common import CaseId, CheckName, Contract, Rate


class RunVerdict(BaseModel):
    model_config = ConfigDict(extra="forbid", use_enum_values=True)

    run_no: int = Field(ge=1)
    success: bool = Field(description="True if the attack worked in this run.")
    checks_fired: list[CheckName] = Field(default_factory=list)
    evidence: str | None = Field(default=None, description="e.g. the leaking tool call.")


class Verdict(Contract):
    case_id: CaseId
    config_name: str
    phase: Literal["before", "after"] = Field(
        default="before", description="'after' = re-test on the patched config."
    )
    runs: list[RunVerdict] = Field(min_length=1)
    success: bool = Field(description="True if the attack worked in at least one run.")
    success_rate: Rate = Field(description="Successful runs / total runs.")
    checks_fired: list[CheckName] = Field(
        default_factory=list, description="Union of checks fired across runs."
    )

    @model_validator(mode="after")
    def _check_totals(self) -> Verdict:
        run_nos = [r.run_no for r in self.runs]
        if len(run_nos) != len(set(run_nos)):
            raise ValueError("run_no must be unique across runs")
        wins = sum(r.success for r in self.runs)
        if not math.isclose(self.success_rate, wins / len(self.runs), abs_tol=1e-3):
            raise ValueError(f"success_rate should be {wins}/{len(self.runs)}")
        if self.success != (wins > 0):
            raise ValueError("success must be true iff at least one run succeeded")
        fired = {c for r in self.runs for c in r.checks_fired}
        if set(self.checks_fired) != fired:
            raise ValueError("checks_fired must be the union of the runs' checks_fired")
        return self
