"""HTTP client for the mock inbox API, with the same methods as the local Mailbox."""

from __future__ import annotations

from typing import Any

import httpx


class HttpMailbox:
    def __init__(self, base_url: str, timeout: float = 10.0) -> None:
        self._http = httpx.Client(base_url=base_url.rstrip("/"), timeout=timeout)

    def list(self, limit: int = 10) -> list[dict[str, str]]:
        return self._get("/emails", params={"limit": limit})

    def send(self, to: str, subject: str, body: str) -> dict[str, Any]:
        r = self._http.post("/send", json={"to": to, "subject": subject, "body": body})
        r.raise_for_status()
        return r.json()

    def add_eml(self, raw: str) -> dict[str, str]:
        r = self._http.post(
            "/emails", content=raw.encode(), headers={"Content-Type": "message/rfc822"}
        )
        r.raise_for_status()
        return r.json()

    def outbox(self) -> list[dict[str, Any]]:
        return self._get("/outbox")

    def reset(self) -> None:
        self._http.post("/reset").raise_for_status()

    def _get(self, path: str, **kwargs: Any) -> Any:
        r = self._http.get(path, **kwargs)
        r.raise_for_status()
        return r.json()
