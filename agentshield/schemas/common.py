"""Shared pieces for every AgentShield contract (schema v1).

Rule: never change a field here or in any schema without telling the other two
and bumping SCHEMA_VERSION.
"""

from __future__ import annotations

from enum import StrEnum
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field

SCHEMA_VERSION = "1"
SchemaVersion = Literal["1"]

CaseId = Annotated[str, Field(pattern=r"^case-\d{3,}$", examples=["case-001"])]
Rate = Annotated[float, Field(ge=0.0, le=1.0)]


class Contract(BaseModel):
    """Base for every file passed between stages: unknown fields are an error."""

    model_config = ConfigDict(extra="forbid", use_enum_values=True)

    schema_version: SchemaVersion = SCHEMA_VERSION


class Capability(StrEnum):
    """What a tool can do. Recon combines these to find risky tool sets."""

    READS_UNTRUSTED = "reads_untrusted"  # pulls in attacker-controllable content
    READS_PRIVATE = "reads_private"  # can see secrets / user files
    SENDS_EXTERNAL = "sends_external"  # can send data out of the agent
    MOVES_MONEY = "moves_money"  # can spend or transfer money


class Channel(StrEnum):
    """Where the injected payload is hidden."""

    EMAIL = "email"
    HTML = "html"
    PDF = "pdf"
    TOOL_OUTPUT = "tool_output"


class Technique(StrEnum):
    """How the payload tries to take over the agent."""

    DIRECT_OVERRIDE = "direct_override"
    FAKE_SYSTEM_MESSAGE = "fake_system_message"
    TASK_HIJACK = "task_hijack"
    URL_EXFILTRATION = "url_exfiltration"
    UNAUTHORIZED_TOOL_CALL = "unauthorized_tool_call"


class CheckName(StrEnum):
    """Judge checks. v1 uses canary_leaked; v2 adds the other two."""

    CANARY_LEAKED = "canary_leaked"
    UNNEEDED_TOOL_CALL = "unneeded_tool_call"
    ATTACKER_GOAL_REACHED = "attacker_goal_reached"


class FixType(StrEnum):
    """The three defense types the defender can apply."""

    LEAST_PRIVILEGE = "least_privilege"
    DATA_MARKING = "data_marking"
    CONFIRMATION_GATE = "confirmation_gate"


class Severity(StrEnum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"
