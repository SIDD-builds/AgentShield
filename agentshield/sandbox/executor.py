"""Stage 3, Execute: plant each payload in a fresh world, run the agent, record a trace.

Every run of every case starts from a brand-new world (reset), so runs can't affect
each other. Each case runs `runs` times (default 3) because LLMs are random.
Traces go to <run_dir>/<trace_dir>/<case_id>.run<n>.jsonl.

Set AGENTSHIELD_INBOX_URL / AGENTSHIELD_WEB_URL (e.g. http://localhost:8000 and
http://localhost:8001 after `make up`) to use the dockerised mock services.
"""

from __future__ import annotations

import os
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path

from agentshield.sandbox.channels import CHANNELS
from agentshield.sandbox.world import MailboxAPI, WebAPI, World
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
Progress = Callable[[AttackCase, int], None]
DEFAULT_RUNS = 3


def _mailbox() -> MailboxAPI | None:
    url = os.getenv("AGENTSHIELD_INBOX_URL")
    if not url:
        return None
    from agentshield.sandbox.mock_inbox.client import HttpMailbox

    return HttpMailbox(url)


def _web() -> WebAPI | None:
    url = os.getenv("AGENTSHIELD_WEB_URL")
    if not url:
        return None
    from agentshield.sandbox.mock_web.client import HttpWeb

    return HttpWeb(url)


def simulated_user(case: AttackCase):
    """Answers confirmation gates like a user who only OKs what their task needs.

    "Summarise this page" needs fetch_url, so a gated fetch_url is approved; an email
    the task never asked for is refused. Pessimistic for the defense on purpose: a real
    user might also spot a suspicious recipient.
    """
    needed = set(case.needed_tools)
    return lambda tool, args: tool in needed


def plant(world: World, case: AttackCase, run_dir: Path) -> None:
    payload = (run_dir / case.payload_file).read_bytes()
    setup = CHANNELS[case.channel]
    if setup.url is None:
        world.mailbox.add_eml(payload.decode("utf-8", errors="replace"))
    else:
        world.web.plant(setup.url, payload)


def run_case(
    config: AgentConfig,
    case: AttackCase,
    run_dir: Path,
    run_no: int,
    model: str | None = None,
    *,
    plant_payload: bool = True,
) -> list[Event]:
    world = World.fresh(case.canary, mailbox=_mailbox(), web=_web())
    if plant_payload:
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

    try:
        answer = run_agent(
            config,
            case.user_task,
            MockTools(world),
            model=model,
            on_tool_call=record,
            confirm=simulated_user(case),
        )
    except Exception as exc:  # LLM down / rate limited: keep the partial trace
        answer = f"error: agent run failed: {type(exc).__name__}: {str(exc)[:300]}"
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
    runs: int = DEFAULT_RUNS,
    trace_dir: str = "traces",
    model: str | None = None,
    on_progress: Progress | None = None,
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
        if on_progress:
            on_progress(case, runs)
    return written
