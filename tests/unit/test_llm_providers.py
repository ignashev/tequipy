"""Tests for multi-provider LLM factory and Anthropic message transformation."""

from __future__ import annotations

import pytest

from src.config import Settings
from src.llm.client import AsyncAnthropicClient, AsyncOpenAICompatibleClient, create_llm_client


def _settings(**overrides: str) -> Settings:
    """Build a Settings object with test defaults, optionally overriding fields."""
    defaults = {
        "LLM_PROVIDER": "lmstudio",
        "LM_STUDIO_BASE_URL": "http://localhost:1234/v1",
        "LM_STUDIO_MODEL": "test-model",
        "OLLAMA_BASE_URL": "http://localhost:11434/v1",
        "OLLAMA_MODEL": "llama3.2",
        "OPENAI_API_KEY": "sk-test",
        "OPENAI_MODEL": "gpt-4o-mini",
        "ANTHROPIC_API_KEY": "sk-ant-test",
        "ANTHROPIC_MODEL": "claude-haiku-4-5-20251001",
    }
    defaults.update(overrides)
    return Settings(**{k.lower(): v for k, v in defaults.items()})


def test_factory_lmstudio() -> None:
    s = _settings(LLM_PROVIDER="lmstudio")
    client = create_llm_client(s)
    assert isinstance(client, AsyncOpenAICompatibleClient)
    assert client._model == "test-model"


def test_factory_ollama() -> None:
    s = _settings(LLM_PROVIDER="ollama")
    client = create_llm_client(s)
    assert isinstance(client, AsyncOpenAICompatibleClient)
    assert client._model == "llama3.2"


def test_factory_openai() -> None:
    s = _settings(LLM_PROVIDER="openai")
    client = create_llm_client(s)
    assert isinstance(client, AsyncOpenAICompatibleClient)
    assert client._model == "gpt-4o-mini"


def test_factory_anthropic() -> None:
    s = _settings(LLM_PROVIDER="anthropic")
    client = create_llm_client(s)
    assert isinstance(client, AsyncAnthropicClient)
    assert client._model == "claude-haiku-4-5-20251001"


def test_factory_unknown_raises() -> None:
    s = _settings(LLM_PROVIDER="groq")
    with pytest.raises(ValueError, match="Unknown LLM_PROVIDER"):
        create_llm_client(s)


def test_anthropic_transforms_tool_results() -> None:
    """Consecutive role='tool' messages must be grouped into one user content block."""
    s = _settings(LLM_PROVIDER="anthropic")
    client = create_llm_client(s)
    assert isinstance(client, AsyncAnthropicClient)

    messages = [
        {"role": "user", "content": "What time is it?"},
        {
            "role": "assistant",
            "content": None,
            "tool_calls": [
                {
                    "id": "call_1",
                    "type": "function",
                    "function": {"name": "get_time", "arguments": "{}"},
                },
                {
                    "id": "call_2",
                    "type": "function",
                    "function": {"name": "get_date", "arguments": "{}"},
                },
            ],
        },
        {"role": "tool", "tool_call_id": "call_1", "content": "12:00"},
        {"role": "tool", "tool_call_id": "call_2", "content": "2025-01-01"},
    ]

    result = client._transform_messages(messages)

    # Should produce: user, assistant, user (grouped tool results)
    assert len(result) == 3
    assert result[0] == {"role": "user", "content": "What time is it?"}

    # Assistant block has tool_use content
    assert result[1]["role"] == "assistant"
    assert len(result[1]["content"]) == 2
    assert result[1]["content"][0]["type"] == "tool_use"
    assert result[1]["content"][0]["id"] == "call_1"

    # Grouped tool results in a single user message
    assert result[2]["role"] == "user"
    assert len(result[2]["content"]) == 2
    assert result[2]["content"][0] == {
        "type": "tool_result",
        "tool_use_id": "call_1",
        "content": "12:00",
    }
    assert result[2]["content"][1] == {
        "type": "tool_result",
        "tool_use_id": "call_2",
        "content": "2025-01-01",
    }
