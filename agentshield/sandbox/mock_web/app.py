"""Mock web server: hosts the HTML/PDF/JSON payloads and logs every request.

Any URL the agent fetches (including exfiltration attempts to evil.test) is logged,
so leaks are visible server-side too. Runs in the sandbox container.
"""

from __future__ import annotations

from fastapi import FastAPI, Request, Response

from agentshield.sandbox.world import Web

app = FastAPI(title="agentshield-mock-web")
web = Web()


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok", "service": "mock_web"}


@app.post("/plant")
async def plant(url: str, request: Request) -> dict[str, str]:
    web.plant(url, await request.body())
    return {"status": "planted", "url": url}


@app.get("/fetch")
def fetch(url: str) -> Response:
    content = web.fetch(url)
    if content is None:
        return Response(status_code=404)
    return Response(content=content, media_type="application/octet-stream")


@app.get("/requests")
def requests() -> list[str]:
    return web.requests()


@app.post("/reset")
def reset() -> dict[str, str]:
    web.reset()
    return {"status": "reset"}
