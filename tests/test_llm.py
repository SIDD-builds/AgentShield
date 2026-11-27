import os
from types import SimpleNamespace

import pytest

from agentshield import llm


def _fake_response(text: str):
    return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=text))])


def test_default_model(monkeypatch):
    monkeypatch.delenv("AGENTSHIELD_MODEL", raising=False)
    assert llm.get_model() == llm.DEFAULT_MODEL


def test_model_from_env(monkeypatch):
    monkeypatch.setenv("AGENTSHIELD_MODEL", "ollama/llama3.2")
    assert llm.get_model() == "ollama/llama3.2"


def test_complete_builds_messages(monkeypatch):
    import litellm

    captured = {}

    def fake_completion(**kwargs):
        captured.update(kwargs)
        return _fake_response("pong")

    monkeypatch.setattr(litellm, "completion", fake_completion)
    monkeypatch.setenv("AGENTSHIELD_MODEL", "groq/test-model")

    assert llm.complete("ping", system="be brief") == "pong"
    assert captured["model"] == "groq/test-model"
    assert captured["messages"] == [
        {"role": "system", "content": "be brief"},
        {"role": "user", "content": "ping"},
    ]
    assert "tools" not in captured


@pytest.mark.llm
@pytest.mark.skipif(
    os.getenv("AGENTSHIELD_LIVE_LLM") != "1", reason="set AGENTSHIELD_LIVE_LLM=1 to call a real LLM"
)
def test_live_llm_call():
    reply = llm.complete("Reply with the single word: pong", max_tokens=10)
    print(f"\n[{llm.get_model()}] -> {reply!r}")
    assert reply.strip()
