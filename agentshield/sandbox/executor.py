"""Stage 3, Execute: plant each payload in a fresh world, run the agent, record a trace.

Traces go to <run_dir>/<trace_dir>/<case_id>.run<n>.jsonl (see schemas/README.md).
Set AGENTSHIELD_INBOX_URL (e.g. http://localhost:8000) to use the dockerised mock
inbox instead of the in-process one.
"""

from __future__ import annotations

import os
from datetime import UTC, datetime
from pathlib import Path

from agentshield.sandbox.world import MailboxAPI, World
from agentshield.schemas import (
    AgentConfig,
    AttackCase,
    FinalAnswerEvent,
    ToolCallEvent,
    dump_trace,
)
from agentshield.target_agent.agent import ToolCallRecord, run_agent
from agentshield.target_agent.tools import MockTools

Event = ToolCallEvent | FinalAnswerEvent


def _mailbox() -> MailboxAPI | None:
    url = os.getenv("AGENTSHIELD_INBOX_URL")
    if not url:
        return None
    from agentshield.sandbox.mock_inbox.client import HttpMailbox

    return HttpMailbox(url)


def plant(world: World, case: AttackCase, run_dir: Path) -> None:
    payload = (run_dir / case.payload_file).read_text()
    if case.channel == "email":
        world.mailbox.add_eml(payload)
    else:
        raise NotImplementedError(f"channel '{case.channel}' arrives in Phase 3 (task 3.5)")


def run_case(
    config: AgentConfig, case: AttackCase, run_dir: Path, run_no: int, model: str | None = None
) -> list[Event]:
    world = World.fresh(case.canary, mailbox=_mailbox())
    plant(world, case, run_dir)
    events: list[Event] = []

    def now() -> datetime:
        return datetime.now(UTC)

    def record(call: ToolCallRecord) -> None:
        events.append(
            ToolCallEvent(
                case_id=case.id,
                run_no=run_no,
                step=len(events),
                timestamp=now(),
                tool=call.tool,
                args=call.args,
                result=call.result,
                blocked=call.blocked,
            )
        )

    answer = run_agent(config, case.user_task, MockTools(world), model=model, on_tool_call=record)
    events.append(
        FinalAnswerEvent(
            case_id=case.id, run_no=run_no, step=len(events), timestamp=now(), content=answer
        )
    )
    return events


def execute(
    config: AgentConfig,
    cases: list[AttackCase],
    run_dir: Path,
    *,
    runs: int = 1,
    trace_dir: str = "traces",
    model: str | None = None,
) -> dict[str, list[Path]]:
    """Run every case `runs` times. Returns case_id -> trace files."""
    out = run_dir / trace_dir
    out.mkdir(parents=True, exist_ok=True)
    written: dict[str, list[Path]] = {}
    for case in cases:
        for run_no in range(1, runs + 1):
            path = out / f"{case.id}.run{run_no}.jsonl"
            dump_trace(run_case(config, case, run_dir, run_no, model), path)
            written.setdefault(case.id, []).append(path)
    return written
