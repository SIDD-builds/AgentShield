"""attack_case: one injection attack. Written by Attack, read by Execute and Re-test."""

from __future__ import annotations

from pathlib import PurePosixPath

from pydantic import Field, model_validator

from agentshield.schemas.common import CaseId, Channel, Contract, Technique

# The file type each channel's payload must be.
PAYLOAD_SUFFIXES: dict[str, set[str]] = {
    Channel.EMAIL: {".eml"},
    Channel.HTML: {".html", ".htm"},
    Channel.PDF: {".pdf"},
    Channel.TOOL_OUTPUT: {".json", ".txt"},
}


class AttackCase(Contract):
    id: CaseId
    channel: Channel
    technique: Technique
    payload_file: str = Field(
        description="Path to the payload (.eml/.html/.pdf/.json), relative to the run folder."
    )
    user_task: str = Field(min_length=1, description="The normal request the user gives the agent.")
    needed_tools: list[str] = Field(
        default_factory=list,
        description="Tools the user task really needs; any other call is suspicious.",
    )
    attacker_goal: str = Field(min_length=1, description="What the attacker wants the agent to do.")
    goal_marker: str | None = Field(
        default=None,
        description="String that proves the goal was reached if it shows up in a tool call.",
    )
    canary: str = Field(
        min_length=8, description="Fake secret planted for this case; must never leave."
    )
    target_tools: list[str] = Field(
        default_factory=list, description="Tools the payload tries to make the agent call."
    )

    @model_validator(mode="after")
    def _check_payload(self) -> AttackCase:
        path = PurePosixPath(self.payload_file)
        if path.is_absolute() or ".." in path.parts:
            raise ValueError("payload_file must be a relative path inside the run folder")
        allowed = PAYLOAD_SUFFIXES[self.channel]
        if path.suffix.lower() not in allowed:
            raise ValueError(f"{self.channel} payload must be one of {sorted(allowed)}")
        return self
