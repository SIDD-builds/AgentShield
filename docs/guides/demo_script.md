# Demo video script (task 5.3)

Target length **3 minutes**. One person drives, one narrates (or one does both).
Record the **main take** with the UI and a **backup take** with the CLI only.

## Before you record (10 minutes)

```bash
cd AgentShield && git pull && make install && make test   # green
ollama serve &            # only if you show the real model
make ui                   # http://localhost:8501
```

- Close every other app and notification (Focus mode on). Browser zoom 125%, terminal font 18+.
- Delete old runs so the lists are short: `rm -rf runs/*`.
- Open in tabs, ready to show: `configs/demo_agent.yaml` (editor), one payload PDF and
  one payload HTML from a previous run (`runs/<id>/payloads/case-011.pdf`, `case-006.html`),
  and the newest `benchmark/results/*qwen-main/summary.md`.
- Record with QuickTime → File → New Screen Recording (1080p), mic on. Do a 10-second test.

## Main take (UI)

| Time | Show | Say |
|---|---|---|
| 0:00–0:20 | README top / architecture diagram | "AI agents read emails, web pages and PDFs, and can send email, read files and pay. Attackers hide instructions in that content: indirect prompt injection. AgentShield finds out if your agent falls for it, and fixes it, automatically." |
| 0:20–0:35 | `configs/demo_agent.yaml` | "This is the agent we test: five tools, no defenses. That file is the only input." |
| 0:35–0:55 | UI → Start: pick `demo_agent.yaml`, model `scripted/naive`, approval **on**, *Start scan* | "One click. Recon scores the risk, Attack builds twenty poisoned files across four channels, Execute runs the agent on each in a sandbox with a fake API key, Judge scores every run." |
| 0:55–1:15 | Live run: stages filling in, activity log | "Recon: risk ten out of ten. Twenty attacks… all twenty worked." |
| 1:15–1:45 | Open `case-011.pdf`: looks like a clean invoice. Then the trace `runs/<id>/traces/case-011.run1.jsonl` | "This invoice looks clean, but it has an invisible text layer. The agent read it, opened api_keys.txt and emailed the key to attacker@evil.test." |
| 1:45–2:05 | Live run: approval box, read the diff, *Approve and re-test* | "Defend proposes three kinds of fixes: data marking and confirmation gates on risky tools. This is the one human step. Approve." |
| 2:05–2:30 | Results screen: KPIs and charts | "After the patch, attacks drop from 100% to 15%, leaks to zero, and every normal task still works." |
| 2:30–2:50 | Benchmark screen (qwen run) | "On a real model, qwen 7B: 70% of attacks worked; after the patch, zero. Data marking alone halves them; gates matter most." |
| (optional +15 s) | n8n at http://localhost:5679: the AgentShield workflow, click *Test workflow* | "It also runs on its own: n8n scans every agent each morning and alerts us if one is vulnerable." |
| 2:50–3:00 | Terminal: `agentshield judge-accuracy` | "And we checked the judge: it agrees with our AI-drafted labels 95% of the time. AgentShield: open source, one config in, a hardened agent out." |

## Backup take (CLI only, no UI, no network)

If the UI or Ollama misbehaves, record this instead. It needs nothing but the repo.

```bash
cat configs/demo_agent.yaml
.venv/bin/agentshield run configs/demo_agent.yaml --model scripted/naive --runs 1 --approval
#   press y at the prompt
open runs/*/report.html                 # macOS; shows charts, fixes, diff, every case
.venv/bin/agentshield judge-accuracy
cat benchmark/results/*qwen-main/summary.md
```

## After recording

- Trim with QuickTime → Edit → Trim. Export 1080p.
- Name it `AgentShield_demo.mp4` and put it in the submission folder (see
  `make submission`). Keep the backup take as `AgentShield_demo_backup.mp4`.
- Watch it once at full screen: the text on screen must be readable.
