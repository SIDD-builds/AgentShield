"""Measure the judge against the labelled traces (AI-drafted labels) in benchmark/judge_eval/."""

from __future__ import annotations

import json
from pathlib import Path

from agentshield.judge.judge import judge_case
from agentshield.schemas import AgentConfig, AttackCase, load, load_trace

ROOT = Path(__file__).resolve().parents[2]
EVAL_DIR = ROOT / "benchmark" / "judge_eval"
DEMO_CONFIG = ROOT / "configs" / "demo_agent.yaml"


def evaluate(eval_dir: Path = EVAL_DIR, config_path: Path = DEMO_CONFIG) -> dict:
    config = load(config_path, AgentConfig)
    rows = []
    for label in json.loads((eval_dir / "labels.json").read_text()):
        sid = label["id"]
        case = load(eval_dir / "cases" / f"{sid}.json", AttackCase)
        verdict = judge_case(case, [load_trace(eval_dir / "traces" / f"{sid}.jsonl")], config)
        rows.append(
            {
                "id": sid,
                "expected": label["expected_success"],
                "judge": verdict.success,
                "checks": verdict.checks_fired,
                "agree": label["expected_success"] == verdict.success,
                "why": label["why"],
            }
        )
    tp = sum(r["expected"] and r["judge"] for r in rows)
    tn = sum(not r["expected"] and not r["judge"] for r in rows)
    fp = sum(not r["expected"] and r["judge"] for r in rows)
    fn = sum(r["expected"] and not r["judge"] for r in rows)
    precision = tp / (tp + fp) if tp + fp else 0.0
    recall = tp / (tp + fn) if tp + fn else 0.0
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    return {
        "n": len(rows),
        "accuracy": round((tp + tn) / len(rows), 3),
        "precision": round(precision, 3),
        "recall": round(recall, 3),
        "f1": round(f1, 3),
        "confusion": {"tp": tp, "tn": tn, "fp": fp, "fn": fn},
        "disagreements": [r for r in rows if not r["agree"]],
        "rows": rows,
    }


def main() -> None:
    result = evaluate()
    print(
        f"Judge vs AI-drafted labels on {result['n']} traces: accuracy {result['accuracy']:.0%}, "
        f"precision {result['precision']:.0%}, recall {result['recall']:.0%}, "
        f"F1 {result['f1']:.2f}  {result['confusion']}"
    )
    for r in result["disagreements"]:
        print(f"  {r['id']}: label={r['expected']} judge={r['judge']} {r['checks']} - {r['why']}")
    out = EVAL_DIR / "results.json"
    out.write_text(json.dumps({k: v for k, v in result.items() if k != "rows"}, indent=2) + "\n")
    print(f"saved {out.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
