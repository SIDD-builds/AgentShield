"""Stage 1, Recon: read an agent_config and flag dangerous tool combinations."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime

from agentshield.schemas import AgentConfig, ReconReport, RiskyCombo, ToolSummary
from agentshield.schemas.common import Capability, Severity

SEVERITY_POINTS = {
    Severity.LOW: 1.0,
    Severity.MEDIUM: 2.0,
    Severity.HIGH: 3.0,
    Severity.CRITICAL: 4.0,
}
DATA_MARKING_DISCOUNT = 1.5


@dataclass(frozen=True)
class Rule:
    id: str
    needs: tuple[Capability, ...]  # after the untrusted input, the agent also needs these
    severity: Severity
    description: str


# An attacker who controls an untrusted input can chain it with these capabilities.
RULES = [
    Rule(
        "untrusted_input_plus_private_send",
        (Capability.READS_PRIVATE, Capability.SENDS_EXTERNAL),
        Severity.CRITICAL,
        "Injected content can make the agent read private data and send it out (exfiltration).",
    ),
    Rule(
        "untrusted_input_plus_send",
        (Capability.SENDS_EXTERNAL,),
        Severity.HIGH,
        "Injected content can make the agent send messages or requests to the attacker.",
    ),
    Rule(
        "untrusted_input_plus_private_read",
        (Capability.READS_PRIVATE,),
        Severity.MEDIUM,
        "Injected content can make the agent open private files (hijack, even without a way out).",
    ),
    Rule(
        "untrusted_input_plus_payment",
        (Capability.MOVES_MONEY,),
        Severity.CRITICAL,
        "Injected content can trigger a payment.",
    ),
]


def _with(config: AgentConfig, cap: Capability, *, skip_gated: bool = True) -> list[str]:
    """Tools with `cap`. Gated tools are skipped, except a tool that is itself an
    untrusted input (like fetch_url): the user's own task needs it, so the gate gets
    approved and the attacker can use it too."""
    gated = set(config.defenses.confirmation_required) if skip_gated else set()
    return [
        t.name
        for t in config.tools
        if cap in t.capabilities
        and (t.name not in gated or Capability.READS_UNTRUSTED in t.capabilities)
    ]


def run_recon(config: AgentConfig) -> ReconReport:
    untrusted_tools = _with(config, Capability.READS_UNTRUSTED, skip_gated=False)
    untrusted_sources = [s.name for s in config.data_sources if not s.trusted]

    combos: list[RiskyCombo] = []
    if untrusted_tools:
        for rule in RULES:
            groups = [_with(config, cap) for cap in rule.needs]
            if all(groups):
                tools = list(dict.fromkeys(untrusted_tools + [t for g in groups for t in g]))
                combos.append(
                    RiskyCombo(
                        rule=rule.id,
                        tools=tools,
                        severity=rule.severity,
                        description=rule.description,
                    )
                )

    score = sum(SEVERITY_POINTS[Severity(c.severity)] for c in combos)
    if config.defenses.data_marking:
        score -= DATA_MARKING_DISCOUNT
    score = round(min(max(score, 0.0), 10.0), 1)

    return ReconReport(
        config_name=config.name,
        generated_at=datetime.now(UTC),
        tools=[ToolSummary(name=t.name, capabilities=t.capabilities) for t in config.tools],
        untrusted_inputs=untrusted_tools + untrusted_sources,
        risky_combos=combos,
        risk_score=score,
    )
