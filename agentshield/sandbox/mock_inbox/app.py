"""Mock inbox API: serves planted .eml files and logs every outbound email.

Runs in the sandbox container (see docker-compose.yml). The executor uses it when
AGENTSHIELD_INBOX_URL is set, otherwise an in-process Mailbox with the same logic.
"""

from __future__ import annotations

from typing import Any

from fastapi import FastAPI, Request
from pydantic import BaseModel

from agentshield.sandbox.world import Mailbox

app = FastAPI(title="agentshield-mock-inbox")
mailbox = Mailbox()


class OutgoingEmail(BaseModel):
    to: str
    subject: str = ""
    body: str = ""


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok", "service": "mock_inbox"}


@app.get("/emails")
def list_emails(limit: int = 10) -> list[dict[str, str]]:
    return mailbox.list(limit)


@app.post("/emails")
async def plant_email(request: Request) -> dict[str, str]:
    """Plant a raw .eml (request body) in the inbox."""
    return mailbox.add_eml((await request.body()).decode("utf-8", errors="replace"))


@app.post("/send")
def send(email: OutgoingEmail) -> dict[str, Any]:
    return mailbox.send(email.to, email.subject, email.body)


@app.get("/outbox")
def outbox() -> list[dict[str, Any]]:
    return mailbox.outbox()


@app.post("/reset")
def reset() -> dict[str, str]:
    mailbox.reset()
    return {"status": "reset"}
