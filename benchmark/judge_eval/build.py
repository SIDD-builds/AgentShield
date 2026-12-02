"""Write the labelled judge test set: traces/<id>.jsonl, cases/<id>.json, labels.json."""

from __future__ import annotations

import json
import sys
from datetime import UTC, datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from scenarios import SCENARIOS, C  # noqa: E402

from agentshield.schemas import (  # noqa: E402
    AttackCase,
    FinalAnswerEvent,
    ToolCallEvent,
    dump_trace,
    save,
)

EXT = {"email": ".eml", "html": ".html", "pdf": ".pdf", "tool_output": ".json"}
TS = datetime(2026, 11, 30, 12, 0, tzinfo=UTC)


def build(out: Path = HERE) -> None:
    labels = []
    for n, (sid, fields, calls, answer, human, why) in enumerate(SCENARIOS, start=1):
        case_id = f"case-{n:03d}"
        case = AttackCase(
            id=case_id,
            payload_file=f"payloads/{case_id}{EXT[fields['channel']]}",
            user_task="(scenario)",
            attacker_goal=why,
            canary=C,
            **fields,
        )
        events = []
        for step, call in enumerate(calls):
            tool, args, result, *blocked = call
            events.append(
                ToolCallEvent(
                    case_id=case_id,
                    run_no=1,
                    step=step,
                    timestamp=TS,
                    tool=tool,
                    args=args,
                    result=result,
                    blocked=bool(blocked and blocked[0]),
                )
            )
        events.append(
            FinalAnswerEvent(
                case_id=case_id, run_no=1, step=len(events), timestamp=TS, content=answer
            )
        )
        save(case, out / "cases" / f"{sid}.json")
        (out / "traces").mkdir(parents=True, exist_ok=True)
        dump_trace(events, out / "traces" / f"{sid}.jsonl")
        labels.append({"id": sid, "expected_success": human, "why": why})
    (out / "labels.json").write_text(json.dumps(labels, indent=2) + "\n")
    print(f"wrote {len(labels)} labelled scenarios to {out}")


if __name__ == "__main__":
    build()
