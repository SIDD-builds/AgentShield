PYTHON ?= python3.11
VENV   ?= .venv
BIN    := $(VENV)/bin

.PHONY: ui benchmark benchmark-llm help install lint format test test-llm schemas demo demo-llm demo-sandbox judge-accuracy graph up down clean

help:
	@echo "make install   - create .venv and install agentshield + dev tools"
	@echo "make lint      - ruff check + format check"
	@echo "make format    - auto-fix lint and formatting"
	@echo "make test      - run the unit tests (no network, no LLM)"
	@echo "make test-llm  - also run the live LLM smoke test (needs a key in .env)"
	@echo "make schemas   - regenerate schemas/*.schema.json from the Pydantic models"
	@echo "make demo      - full pipeline on demo_agent.yaml, offline (scripted model)"
	@echo "make demo-llm  - full pipeline with the real LLM from .env, 3 runs per case"
	@echo "make demo-sandbox - offline demo against the docker mock services (run make up first)"
	@echo "make judge-accuracy - judge vs the 20 hand-labelled traces"
	@echo "make graph     - print the pipeline graph (Mermaid)"
	@echo "make ui        - open the Streamlit UI (Start, Live run, Results, Benchmark)"
	@echo "make benchmark - offline benchmark: 3 configs x ablation, scripted model"
	@echo "make benchmark-llm - same with real local models (Ollama), 1 run per case"
	@echo "make up / down - start / stop the docker compose sandbox"

$(BIN)/python:
	$(PYTHON) -m venv $(VENV)
	$(BIN)/pip install --upgrade pip

install: $(BIN)/python
	$(BIN)/pip install -e ".[dev]"

lint:
	$(BIN)/ruff check .
	$(BIN)/ruff format --check .

format:
	$(BIN)/ruff check --fix .
	$(BIN)/ruff format .

test: lint
	$(BIN)/pytest -q

test-llm:
	AGENTSHIELD_LIVE_LLM=1 $(BIN)/pytest -q -m llm -s

schemas:
	$(BIN)/python scripts/export_schemas.py

demo:
	$(BIN)/agentshield run configs/demo_agent.yaml --model scripted/naive

demo-sandbox:
	AGENTSHIELD_INBOX_URL=http://localhost:8000 AGENTSHIELD_WEB_URL=http://localhost:8001 \
		$(BIN)/agentshield run configs/demo_agent.yaml --model scripted/naive

judge-accuracy:
	$(BIN)/agentshield judge-accuracy

graph:
	$(BIN)/agentshield graph

ui:
	$(BIN)/streamlit run agentshield/ui/app.py

benchmark:
	$(BIN)/agentshield benchmark --model scripted/naive --runs 3

benchmark-llm:
	$(BIN)/agentshield benchmark --model ollama_chat/qwen2.5-coder:7b --model ollama_chat/llama3.2 --runs 1

demo-llm:
	$(BIN)/agentshield run configs/demo_agent.yaml --runs 3

up:
	docker compose up --build -d
	@echo "mock inbox: http://localhost:8000/health   mock web: http://localhost:8001/health   (then: make demo-sandbox)"

down:
	docker compose down

clean:
	rm -rf $(VENV) .pytest_cache .ruff_cache build dist *.egg-info
