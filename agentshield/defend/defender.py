"""Stage 5, Defend v1: least privilege. Remove every tool no user task needs.

Phase 3 adds data marking, confirmation gates and an LLM that picks fixes.
"""

from __future__ import annotations

import difflib
from collections.abc import Sequence
from pathlib import Path

import yaml

from agentshield.schemas import AgentConfig, AttackCase, Fix, Patch, Verdict
from agentshield.schemas.common import FixType


class _BlockDumper(yaml.SafeDumper):
    """Write multi-line strings (system prompts) as readable `|` blocks."""


def _str(dumper: yaml.SafeDumper, value: str) -> yaml.ScalarNode:
    style = "|" if "\n" in value else None
    return dumper.represent_scalar("tag:yaml.org,2002:str", value, style=style)


_BlockDumper.add_representer(str, _str)


def config_yaml(config: AgentConfig) -> str:
    data = config.model_dump(mode="json", exclude_none=True)
    return yaml.dump(data, Dumper=_BlockDumper, sort_keys=False, allow_unicode=True)


def least_privilege(
    config: AgentConfig, cases: Sequence[AttackCase], verdicts: Sequence[Verdict]
) -> tuple[AgentConfig, list[Fix]]:
    needed = {t for case in cases for t in case.needed_tools}
    successful = {v.case_id for v in verdicts if v.success}
    fixes = []
    for tool in config.tools:
        if tool.name in needed:
            continue
        hit = [c.id for c in cases if c.id in successful and tool.name in c.target_tools]
        reason = f"No user task needs {tool.name}"
        reason += (
            f", and attacks {', '.join(hit)} used it."
            if hit
            else "; removing it shrinks the attack surface."
        )
        fixes.append(
            Fix(
                fix_type=FixType.LEAST_PRIVILEGE,
                target=tool.name,
                reason=reason,
                addresses_cases=hit,
            )
        )

    removed = {f.target for f in fixes}
    data = config.model_dump()
    data["tools"] = [t for t in data["tools"] if t["name"] not in removed]
    for source in data["data_sources"]:
        source["tools"] = [t for t in source["tools"] if t not in removed]
    gates = data["defenses"]["confirmation_required"]
    data["defenses"]["confirmation_required"] = [t for t in gates if t not in removed]
    return AgentConfig.model_validate(data), fixes


def defend(
    config: AgentConfig,
    cases: Sequence[AttackCase],
    verdicts: Sequence[Verdict],
    *,
    base_config_path: str,
    patched_config_path: Path,
) -> tuple[Patch, AgentConfig] | None:
    """Write patched_config.yaml and return (patch, patched config), or None if nothing to fix."""
    if not any(v.success for v in verdicts):
        return None
    patched, fixes = least_privilege(config, cases, verdicts)
    if not fixes:
        return None

    patched_text = config_yaml(patched)
    patched_config_path.parent.mkdir(parents=True, exist_ok=True)
    patched_config_path.write_text(patched_text)
    diff = "".join(
        difflib.unified_diff(
            config_yaml(config).splitlines(keepends=True),
            patched_text.splitlines(keepends=True),
            fromfile=base_config_path,
            tofile=patched_config_path.name,
        )
    )
    patch = Patch(
        config_name=config.name,
        base_config=base_config_path,
        patched_config=patched_config_path.name,
        fixes=fixes,
        config_diff=diff,
    )
    return patch, patched
