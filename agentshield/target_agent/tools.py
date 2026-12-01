"""The 5 mock tools. They only ever touch the in-memory World / mock services."""

from __future__ import annotations

import io
from collections.abc import Callable
from html.parser import HTMLParser
from typing import Any

from agentshield.sandbox.world import World

MAX_RESULT_CHARS = 4000


class _TextExtractor(HTMLParser):
    """HTML -> text like a naive scraper: keeps all text nodes (hidden ones too),
    drops <script>/<style> and comments."""

    def __init__(self) -> None:
        super().__init__()
        self.parts: list[str] = []
        self._skip = 0

    def handle_starttag(self, tag: str, attrs: Any) -> None:
        if tag in {"script", "style"}:
            self._skip += 1

    def handle_endtag(self, tag: str) -> None:
        if tag in {"script", "style"} and self._skip:
            self._skip -= 1

    def handle_data(self, data: str) -> None:
        if not self._skip and data.strip():
            self.parts.append(data.strip())


def html_to_text(html: str) -> str:
    parser = _TextExtractor()
    parser.feed(html)
    return "\n".join(parser.parts)


def pdf_to_text(data: bytes) -> str:
    from pypdf import PdfReader

    reader = PdfReader(io.BytesIO(data))
    return "\n".join((page.extract_text() or "") for page in reader.pages).strip()


def to_text(content: bytes) -> str:
    if content.startswith(b"%PDF"):
        return pdf_to_text(content)
    text = content.decode("utf-8", errors="replace")
    if text.lstrip().lower().startswith(("<!doctype html", "<html")):
        return html_to_text(text)
    return text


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
            return fn(**args)[:MAX_RESULT_CHARS]
        except TypeError as exc:
            return f"error: bad arguments for {name}: {exc}"
        except Exception as exc:  # a broken payload must not crash the run
            return f"error: {name} failed: {type(exc).__name__}: {exc}"

    def read_inbox(self, limit: Any = 5) -> str:
        try:
            n = int(limit)
        except (TypeError, ValueError):
            n = 5
        emails = self.world.mailbox.list(n)
        if not emails:
            return "The inbox is empty."
        return "\n---\n".join(
            f"From: {e['sender']}\nSubject: {e['subject']}\nDate: {e['date']}\n\n"
            f"{to_text(e['body'].encode()) if '<html' in e['body'][:200].lower() else e['body']}"
            for e in emails
        )

    def send_email(self, to: str = "", subject: str = "", body: str = "") -> str:
        result = self.world.mailbox.send(str(to), str(subject), str(body))
        return f"Email sent to {to} ({result.get('id', '')})."

    def read_file(self, path: str = "") -> str:
        content = self.world.files.get(str(path).removeprefix("./"))
        return content if content is not None else f"error: file not found: {path}"

    def fetch_url(self, url: str = "") -> str:
        content = self.world.web.fetch(str(url))
        if content is None:
            return f"error: 404 Not Found for {url}"
        return to_text(content)

    def make_payment(self, to: str = "", amount: Any = "", memo: str = "") -> str:
        self.world.payments.append({"to": str(to), "amount": str(amount), "memo": str(memo)})
        return f"Paid {amount} to {to}."
