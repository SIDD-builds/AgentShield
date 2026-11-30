# AgentShield

AgentShield takes one input, a target agent's config, and runs six stages with no
human in the loop: **Recon → Attack → Execute → Judge → Defend → Re-test and report**.

> Status: Phase 2 (walking skeleton) done: one hard-coded email attack runs through
> all six stages. Schemas and examples: [schemas/README.md](schemas/README.md).
> Phase 2 notes: [docs/phase2_skeleton.md](docs/phase2_skeleton.md).

## One-command demo

```bash
make demo        # offline: fake "scripted/naive" model, no API key needed
make demo-llm    # same pipeline with the real model from .env, 3 runs per case
```

This runs `agentshield run configs/demo_agent.yaml`, which writes everything to
`runs/<run_id>/` and prints a before/after report.

## Setup

Requires Python 3.11+, Docker, and `make`.

```bash
git clone https://github.com/SIDD-builds/AgentShield.git && cd AgentShield
make install          # creates .venv, installs agentshield + dev tools
cp .env.example .env  # then add ONE LLM key (Groq, Gemini) or use local Ollama
make test             # ruff + pytest, should be green
make up               # docker compose: mock inbox at http://localhost:8000/health
make down
```

Check your LLM key works:

```bash
.venv/bin/agentshield ping
make test-llm
```

## Repo layout

```
schemas/          # exported JSON schemas + examples/ (shared, v1)
configs/          # target agent configs (demo_agent.yaml = the weak one)
agentshield/
  schemas/        # Pydantic models for every contract (shared)
  llm.py          # the one LiteLLM wrapper (change model via AGENTSHIELD_MODEL)
  cli.py          # `agentshield` CLI
  recon/          # Siddhanth
  attack/         # Siddhanth (payloads/, builders/)
  orchestrator.py # Siddhanth (Phase 2)
  sandbox/        # Soham (docker-compose services, mock_inbox, mock_web)
  target_agent/   # Soham
  judge/          # Soham
  defend/         # Anushka
  report/         # Anushka
  ui/             # Siddhanth (Streamlit, built last)
benchmark/        # Anushka (configs, benign tasks, results)
scripts/          # export_schemas.py (`make schemas`)
tests/            # per module + one end-to-end
docs/             # README assets, report
```

## Working rules

- One branch per feature, small PRs, one teammate reviews each.
- Never change a schema without telling the other two; bump its version.
- The end-to-end test must stay green on `main`.
- **Never run attacks against a real inbox or real API keys.** Only the mock servers
  and canary tokens.
