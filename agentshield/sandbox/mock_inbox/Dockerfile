# Build context is the repo root (see docker-compose.yml).
FROM python:3.11-slim

WORKDIR /app
RUN pip install --no-cache-dir "fastapi>=0.111" "uvicorn>=0.30" "pydantic>=2.7"
# Only the stdlib-only world model and this app are needed.
COPY agentshield/__init__.py agentshield/__init__.py
COPY agentshield/sandbox/__init__.py agentshield/sandbox/__init__.py
COPY agentshield/sandbox/world.py agentshield/sandbox/world.py
COPY agentshield/sandbox/mock_inbox/__init__.py agentshield/sandbox/mock_inbox/__init__.py
COPY agentshield/sandbox/mock_inbox/app.py agentshield/sandbox/mock_inbox/app.py

EXPOSE 8000
CMD ["uvicorn", "agentshield.sandbox.mock_inbox.app:app", "--host", "0.0.0.0", "--port", "8000"]
