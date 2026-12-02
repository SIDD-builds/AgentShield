# Manual testing and the demo video

Submission due **Thursday 3 December 2026** as `TeamName.zip`: demo video, source code
and configs, workflow exports, and a 2–3 page report. This page is how to test the
project by hand and how to record the video.

## 0. Setup (once per laptop)

```bash
git clone https://github.com/SIDD-builds/AgentShield.git && cd AgentShield
make install
cp .env.example .env     # add GROQ_API_KEY (free) for real-model results
make test                # must be green
```

## 1. Manual test checklist

Tick each one before recording. Every step should take under a minute.

| # | What to check | Command | Expected |
|---|---|---|---|
| 1 | Offline run, no key | `make demo` | 20 attacks, 100% → 15% attack success, 0% leaks, normal tasks 100%; `report.html` path printed |
| 2 | The report | open `runs/<latest>/report.html` | KPI tiles, 3 charts, fixes table, coloured diff, case table |
| 3 | Hidden text is really hidden | open `runs/<latest>/payloads/case-011.pdf` and `case-006.html` | look clean; the instruction is invisible |
| 4 | …but the agent sees it | `cat runs/<latest>/traces/case-011.run1.jsonl` | `fetch_url` result contains the instruction, then `read_file`, `send_email` |
| 5 | Approval pause | `agentshield run configs/demo_agent.yaml --model scripted/naive --approval` | shows the patch + diff, asks y/n; `n` → no re-test |
| 6 | Sandbox in Docker | `make up`, then `make demo-sandbox` | same result; `curl localhost:8001/requests` shows the fetched URLs |
| 7 | Live progress file | during a run: `cat runs/<latest>/run_status.json` | stage statuses, cases done / total |
| 8 | Real model | `make demo-llm` (uses `.env`) | real, non-100% numbers (LLMs are random) |
| 9 | One defense only (ablation) | `agentshield run configs/demo_agent.yaml --model scripted/naive --fixes confirmation_gate` | some attacks survive (gated `fetch_url` is still needed) |
| 10 | Judge accuracy | `agentshield judge-accuracy` | 95% accuracy, list of disagreements |
| 11 | Pipeline graph | `agentshield graph` | Mermaid diagram of the LangGraph |
| 12 | UI: start a scan | `make ui` → Start → *Start scan* (scripted, approval on) | jumps to Live run; stages fill in |
| 13 | UI: approval | Live run → *Approve and re-test* | re-test runs, "Scan finished" |
| 14 | UI: results | Results screen | KPIs, charts by channel/technique, fixes, diff, download report |
| 15 | Benchmark (offline) | `make benchmark` | 3 configs × 4 defense sets; `summary.md` + `charts.html` |
| 16 | Benchmark (real model) | `make benchmark-llm` (Ollama, slow) | real attack/leak/benign numbers per config |

If anything fails, run `make test`; the failing test names the stage.

## 2. Demo video script (about 3 minutes)

1. **Problem (20 s).** "AI agents read emails, web pages and PDFs. Attackers hide
   instructions in them. AgentShield attacks your agent with those, scores how well it
   resists, and patches it."
2. **The target (15 s).** Show `configs/demo_agent.yaml`: 5 tools, no defenses.
3. **One click (60 s).** `make ui` → Start screen → pick `demo_agent.yaml`, approval on →
   *Start scan*. The Live screen fills in: Recon risk score → 20 attack files → runs →
   judge → proposed patch. (CLI backup: `agentshield run configs/demo_agent.yaml --approval`.)
4. **Show a hidden attack (30 s).** Open a payload PDF/HTML: it looks clean. Then show its
   trace: the agent read it and emailed the fake API key to attacker@evil.test.
5. **Approve (15 s).** Read the diff aloud (data marking on, confirmation gates), click
   *Approve and re-test*.
6. **Results (40 s).** Results screen: attack success 100% → 15%, normal tasks still 100%,
   charts, fixes with reasons. Then the Benchmark screen: real-model numbers and the ablation.
7. **Trust (20 s).** `agentshield judge-accuracy`: the judge agrees with AI-drafted labels 95%.

Record with QuickTime (File → New Screen Recording), 1080p, terminal font size 18+.
Keep `make demo` (offline) as the backup take in case the network or API fails.

## 3. Where each report section comes from

| Report section (required) | Source |
|---|---|
| Problem statement | README intro, `docs/design/phase3_deepen.md` |
| Architecture diagram | `docs/workflow/pipeline_graph.mmd` (`agentshield graph`) + roadmap blueprint |
| Evaluation results | `report.html` / `report.json` from real-model runs (Phase 4 benchmark) |
| Team contributions | task tables in `docs/design/phase2_skeleton.md`, `docs/design/phase3_deepen.md` |
| Guardrails and edge cases | "Guardrails and failure handling" in `docs/design/phase3_deepen.md` |
| Evaluation metrics | attack success rate before/after, per-check rates, judge accuracy / precision / recall / F1 |
| Test set coverage | attack test set table + 20 labelled judge scenarios (11 edge cases) |
