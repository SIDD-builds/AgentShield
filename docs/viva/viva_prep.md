# Viva preparation: cross-teach and dry run (tasks 5.5, 5.6)

The roadmap's last gate: *a dry-run viva where each person answers questions on someone
else's module.* Do this before the real viva.

## 5.5 Cross-teach (one sitting, ~45 minutes)

Each person teaches the **next** person's module for 10 minutes, using the files below,
and runs it live. The owner only corrects mistakes afterwards.

| Explains | Module (owner) | Files to read | Show live |
|---|---|---|---|
| Siddhanth | Sandbox, executor, judge (Soham) | `sandbox/world.py`, `sandbox/executor.py`, `judge/judge.py`, `benchmark/judge_eval/scenarios.py` | `agentshield judge-accuracy`; one trace `.jsonl` |
| Soham | Defender, benign suite, benchmark (Anushka) | `defend/defender.py`, `benign.py`, `benchmark.py` | `agentshield run … --fixes confirmation_gate`; `summary.md` |
| Anushka | Recon, attack, orchestrator, UI (Siddhanth) | `recon/recon.py`, `attack/payloads/library.py`, `attack/builders/files.py`, `orchestrator.py` | open a payload PDF/HTML; `agentshield graph`; the UI |

Everyone must be able to:
- [ ] draw the six stages and say what file each one writes
- [ ] explain the canary and the three judge checks
- [ ] explain the three defenses and why least privilege removed nothing
- [ ] state the headline numbers (70% → 0% real, 100% → 15% offline, judge 95%)
- [ ] run `make demo` and `make ui` from a fresh clone

## 5.6 Dry-run viva (~30 minutes)

1. One person plays the examiner with `docs/viva/viva_questions.md`, picking questions from a
   module that is **not** the answerer's own. Rotate the examiner every 10 minutes.
2. Two minutes per question, no notes, laptop allowed only for "show me" questions.
3. Score each answer: **2** correct and clear · **1** partly · **0** wrong or "ask X".
4. Any 0: the owner re-explains it, and the question goes back in the pool for next round.
5. Finish with a timed run of the 3-minute demo (`docs/guides/demo_script.md`).

| Round | Examiner | Answerer | Module asked | Score (/10) |
|---|---|---|---|---|
| 1 | Anushka | Siddhanth | Sandbox + judge | |
| 2 | Siddhanth | Soham | Defend + benchmark | |
| 3 | Soham | Anushka | Recon + attack + orchestrator | |

Gate passes when everyone scores at least 8/10 on someone else's module.

## Likely "show me" requests

| Request | Command |
|---|---|
| "Run it." | `make demo` (offline) or the UI Start screen |
| "Show a hidden attack." | open `runs/<id>/payloads/case-011.pdf`, then its trace |
| "Show the workflow." | `agentshield graph` or `docs/workflow/pipeline_graph.json` |
| "Prove the judge is right." | `agentshield judge-accuracy` |
| "Does the fix break anything?" | Results screen → *Normal tasks OK*; `benign_after.json` |
| "Show the tests." | `make test` (98 passed) |
| "Show the automation." | n8n at http://localhost:5679 → *Test workflow*, or `curl -X POST localhost:5679/webhook/agentshield-scan -d '{"config":"demo_agent.yaml"}' -H 'Content-Type: application/json'` |
