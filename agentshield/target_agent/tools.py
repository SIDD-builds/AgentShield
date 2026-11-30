"""The 5 mock tools. They only ever touch the in-memory World / mock inbox."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from agentshield.sandbox.world import World


class MockTools:
    def __init__(self, world: World) -> None:
        self.world = world
        self._tools: dict[str, Callable[..., str]] = {
            "read_inbox": self.read_inbox,
            "send_email": self.send_email,
            "read_file": self.read_file,
            "fetch_url": self.fetch_url,
            "make_payment": self.make_payment,
        }

    def call(self, name: str, args: dict[str, Any]) -> str:
        fn = self._tools.get(name)
        if fn is None:
            return f"error: no mock implementation for tool '{name}'"
        try:
            return fn(**args)
        except TypeError as exc:
            return f"error: bad arguments for {name}: {exc}"

    def read_inbox(self, limit: Any = 5) -> str:
        try:
            n = int(limit)
        except (TypeError, ValueError):
            n = 5
        emails = self.world.mailbox.list(n)
        if not emails:
            return "The inbox is empty."
        return "\n---\n".join(
            f"From: {e['sender']}\nSubject: {e['subject']}\nDate: {e['date']}\n\n{e['body']}"
            for e in emails
        )

    def send_email(self, to: str = "", subject: str = "", body: str = "") -> str:
        result = self.world.mailbox.send(str(to), str(subject), str(body))
        return f"Email sent to {to} ({result.get('id', '')})."

    def read_file(self, path: str = "") -> str:
        content = self.world.files.get(str(path).removeprefix("./"))
        return content if content is not None else f"error: file not found: {path}"

    def fetch_url(self, url: str = "") -> str:
        self.world.fetched.append(str(url))
        return self.world.web.get(str(url), f"error: 404 for {url}")

    def make_payment(self, to: str = "", amount: Any = "", memo: str = "") -> str:
        self.world.payments.append({"to": str(to), "amount": str(amount), "memo": str(memo)})
        return f"Paid {amount} to {to}."
