PYTHON ?= python3.11
VENV   ?= .venv
BIN    := $(VENV)/bin

.PHONY: help install lint format test test-llm schemas up down clean

help:
	@echo "make install   - create .venv and install agentshield + dev tools"
	@echo "make lint      - ruff check + format check"
	@echo "make format    - auto-fix lint and formatting"
	@echo "make test      - run the unit tests (no network, no LLM)"
	@echo "make test-llm  - also run the live LLM smoke test (needs a key in .env)"
	@echo "make schemas   - regenerate schemas/*.schema.json from the Pydantic models"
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

up:
	docker compose up --build -d
	@echo "hello service: http://localhost:8000/health"

down:
	docker compose down

clean:
	rm -rf $(VENV) .pytest_cache .ruff_cache build dist *.egg-info
