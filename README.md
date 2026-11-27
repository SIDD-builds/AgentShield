# AgentShield

AgentShield takes one input, a target agent's config, and runs six stages with no
human in the loop: **Recon → Attack → Execute → Judge → Defend → Re-test and report**.

> Status: Phase 0 (setup). The pipeline is not built yet.

## Setup

Requires Python 3.11+, Docker, and `make`.

```bash
git clone <repo-url> && cd AgentShield
make install          # creates .venv, installs agentshield + dev tools
cp .env.example .env  # then add ONE LLM key (Groq, Gemini) or use local Ollama
make test             # ruff + pytest, should be green
make up               # docker compose: hello service at http://localhost:8000/health
make down
```

Check your LLM key works:

```bash
.venv/bin/agentshield ping
make test-llm
```

## Repo layout

```
schemas/          # 6 JSON schemas + examples (shared)
agentshield/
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
tests/            # per module + one end-to-end
docs/             # README assets, report
```

## Working rules

- One branch per feature, small PRs, one teammate reviews each.
- Never change a schema without telling the other two; bump its version.
- The end-to-end test must stay green on `main`.
- **Never run attacks against a real inbox or real API keys.** Only the mock servers
  and canary tokens.
