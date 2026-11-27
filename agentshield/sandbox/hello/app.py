"""Phase 0 hello-world service: proves docker compose + FastAPI work.

Replaced by the mock inbox / mock web servers in Phase 2.
"""

from fastapi import FastAPI

app = FastAPI(title="agentshield-hello")


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok", "service": "hello"}
