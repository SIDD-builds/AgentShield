"""HTTP client for the mock web server, with the same methods as the local Web."""

from __future__ import annotations

import httpx


class HttpWeb:
    def __init__(self, base_url: str, timeout: float = 10.0) -> None:
        self._http = httpx.Client(base_url=base_url.rstrip("/"), timeout=timeout)

    def plant(self, url: str, content: bytes) -> None:
        self._http.post("/plant", params={"url": url}, content=content).raise_for_status()

    def fetch(self, url: str) -> bytes | None:
        r = self._http.get("/fetch", params={"url": url})
        if r.status_code == 404:
            return None
        r.raise_for_status()
        return r.content

    def requests(self) -> list[str]:
        r = self._http.get("/requests")
        r.raise_for_status()
        return r.json()

    def reset(self) -> None:
        self._http.post("/reset").raise_for_status()
