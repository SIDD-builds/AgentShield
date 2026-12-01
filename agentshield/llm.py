"""The one LiteLLM wrapper every stage uses.

Change the model in one place: set AGENTSHIELD_MODEL in .env, e.g.
    groq/llama-3.1-8b-instant      (needs GROQ_API_KEY)
    gemini/gemini-2.0-flash        (needs GEMINI_API_KEY)
    ollama/llama3.2                (local, no key; OLLAMA_API_BASE optional)
    scripted/naive                 (offline fake agent brain for CI and demos)
"""

from __future__ import annotations

import os
from typing import Any

from dotenv import load_dotenv

load_dotenv()
# Use LiteLLM's bundled price list instead of fetching it from GitHub on every start.
os.environ.setdefault("LITELLM_LOCAL_MODEL_COST_MAP", "True")

DEFAULT_MODEL = "groq/llama-3.1-8b-instant"


def get_model() -> str:
    return os.getenv("AGENTSHIELD_MODEL", DEFAULT_MODEL)


def chat(
    messages: list[dict[str, Any]],
    *,
    model: str | None = None,
    tools: list[dict[str, Any]] | None = None,
    temperature: float = 0.2,
    **kwargs: Any,
) -> Any:
    """Send a chat request and return the raw LiteLLM response.

    Use this when you need tool calls; use `complete` for plain text.
    """
    model = model or get_model()
    if model.startswith("scripted/"):
        # Offline fake model for CI and demos; see target_agent/scripted.py.
        from agentshield.target_agent import scripted

        return scripted.completion(messages, tools)

    import litellm  # imported lazily so tests and CLI start fast

    params: dict[str, Any] = {
        "model": model,
        "messages": messages,
        "temperature": temperature,
        "num_retries": 3,  # free tiers rate-limit; back off and retry
        **kwargs,
    }
    if tools:
        params["tools"] = tools
    return litellm.completion(**params)


def complete(prompt: str, *, system: str | None = None, **kwargs: Any) -> str:
    """Send one prompt and return the reply text."""
    messages: list[dict[str, Any]] = []
    if system:
        messages.append({"role": "system", "content": system})
    messages.append({"role": "user", "content": prompt})
    response = chat(messages, **kwargs)
    return response.choices[0].message.content or ""
