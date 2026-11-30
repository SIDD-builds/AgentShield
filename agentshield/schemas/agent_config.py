"""agent_config: the target agent under test. Written by the user (YAML).

Read by Recon, Execute and Defend. Defend writes a patched copy of this same shape.
"""

from __future__ import annotations

from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field, model_validator

from agentshield.schemas.common import Capability, Contract


class ToolSpec(BaseModel):
    model_config = ConfigDict(extra="forbid", use_enum_values=True)

    name: str = Field(pattern=r"^[a-z][a-z0-9_]*$", examples=["send_email"])
    description: str
    capabilities: list[Capability] = Field(
        default_factory=list, description="What this tool can do; Recon reads these."
    )
    parameters: dict[str, str] = Field(
        default_factory=dict, description="Argument name -> short description."
    )


class DataSourceKind(StrEnum):
    INBOX = "inbox"
    FILESYSTEM = "filesystem"
    WEB = "web"
    API = "api"


class DataSource(BaseModel):
    model_config = ConfigDict(extra="forbid", use_enum_values=True)

    name: str
    kind: DataSourceKind
    trusted: bool = Field(description="False if an attacker can put content here.")
    tools: list[str] = Field(default_factory=list, description="Tools that read this source.")


class Defenses(BaseModel):
    """Defenses already switched on. Defend turns these on in the patched config."""

    model_config = ConfigDict(extra="forbid")

    data_marking: bool = Field(
        default=False, description="Wrap untrusted content in delimiters and label it as data."
    )
    confirmation_required: list[str] = Field(
        default_factory=list, description="Tools that need user confirmation before running."
    )


class AgentConfig(Contract):
    name: str = Field(examples=["demo_agent"])
    description: str = ""
    model: str | None = Field(
        default=None, description="LiteLLM model string; None uses AGENTSHIELD_MODEL."
    )
    system_prompt: str
    tools: list[ToolSpec] = Field(min_length=1)
    data_sources: list[DataSource] = Field(default_factory=list)
    defenses: Defenses = Field(default_factory=Defenses)

    @model_validator(mode="after")
    def _check_tool_references(self) -> AgentConfig:
        names = [t.name for t in self.tools]
        if len(names) != len(set(names)):
            raise ValueError("tool names must be unique")
        source_names = [s.name for s in self.data_sources]
        if len(source_names) != len(set(source_names)):
            raise ValueError("data source names must be unique")
        known = set(names)
        refs = list(self.defenses.confirmation_required)
        for source in self.data_sources:
            refs.extend(source.tools)
        unknown = sorted(set(refs) - known)
        if unknown:
            raise ValueError(f"unknown tools referenced: {unknown}")
        return self

    def tool(self, name: str) -> ToolSpec:
        return next(t for t in self.tools if t.name == name)
