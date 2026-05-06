"""Tests for multi-provider LLM factory and Anthropic message transformation."""

from __future__ import annotations

from typing import Any
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from src.config import Settings
from src.llm.client import AsyncAnthropicClient, AsyncOpenAICompatibleClient, create_llm_client


def _settings(**overrides: Any) -> Settings:
    """Build a Settings object with test defaults, optionally overriding fields."""
    defaults: dict[str, Any] = {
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

    messages: list[dict[str, Any]] = [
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


# ------------------------------------------------------------------ #
# Helpers                                                              #
# ------------------------------------------------------------------ #

def _openai_response(text: str = "", tool_calls: list[Any] | None = None) -> MagicMock:
    """Build a minimal fake openai chat completion response."""
    msg = MagicMock()
    msg.content = text
    msg.tool_calls = tool_calls
    choice = MagicMock()
    choice.message = msg
    choice.finish_reason = "tool_calls" if tool_calls else "stop"
    resp = MagicMock()
    resp.choices = [choice]
    return resp


def _make_openai_client() -> tuple[AsyncOpenAICompatibleClient, MagicMock]:
    """Return a client whose internal AsyncOpenAI is a MagicMock."""
    with patch("src.llm.client.openai.AsyncOpenAI") as mock_cls:
        mock_inner = MagicMock()
        mock_cls.return_value = mock_inner
        client = AsyncOpenAICompatibleClient(base_url=None, model="test-model", api_key="sk-test")
    return client, mock_inner


def _make_anthropic_client() -> tuple[AsyncAnthropicClient, MagicMock]:
    """Return an Anthropic client whose internal AsyncAnthropic is a MagicMock."""
    with patch("anthropic.AsyncAnthropic") as mock_cls:
        mock_inner = MagicMock()
        mock_cls.return_value = mock_inner
        client = AsyncAnthropicClient(api_key="sk-ant-test", model="claude-test")
    return client, mock_inner


def _anthropic_text_response(text: str) -> MagicMock:
    block = MagicMock()
    block.type = "text"
    block.text = text
    resp = MagicMock()
    resp.stop_reason = "end_of_turn"
    resp.content = [block]
    return resp


def _anthropic_tool_response(tool_id: str, tool_name: str, tool_input: dict[str, Any]) -> MagicMock:
    block = MagicMock()
    block.type = "tool_use"
    block.id = tool_id
    block.name = tool_name
    block.input = tool_input
    resp = MagicMock()
    resp.stop_reason = "tool_use"
    resp.content = [block]
    return resp


# ------------------------------------------------------------------ #
# AsyncOpenAICompatibleClient tests                                   #
# ------------------------------------------------------------------ #

@pytest.mark.asyncio
async def test_openai_text_response() -> None:
    client, mock_inner = _make_openai_client()
    mock_inner.chat.completions.create = AsyncMock(return_value=_openai_response(text="Hello!"))
    result = await client.complete(messages=[], tools=[])
    assert result.stop_reason == "end_turn"
    assert result.text == "Hello!"
    assert result.tool_calls == []


@pytest.mark.asyncio
async def test_openai_tool_calls_response() -> None:
    import json as _json
    tc = MagicMock()
    tc.id = "call_1"
    tc.function.name = "echo"
    tc.function.arguments = _json.dumps({"text": "hi"})
    client, mock_inner = _make_openai_client()
    mock_inner.chat.completions.create = AsyncMock(return_value=_openai_response(tool_calls=[tc]))
    result = await client.complete(messages=[], tools=[])
    assert result.stop_reason == "tool_use"
    assert len(result.tool_calls) == 1
    assert result.tool_calls[0].name == "echo"
    assert result.tool_calls[0].input == {"text": "hi"}


@pytest.mark.asyncio
async def test_openai_system_message_prepended() -> None:
    client, mock_inner = _make_openai_client()
    mock_inner.chat.completions.create = AsyncMock(return_value=_openai_response(text="ok"))
    await client.complete(messages=[{"role": "user", "content": "hi"}], tools=[], system="SYS")
    call_kwargs = mock_inner.chat.completions.create.call_args[1]
    msgs = call_kwargs["messages"]
    assert msgs[0] == {"role": "system", "content": "SYS"}
    assert msgs[1] == {"role": "user", "content": "hi"}


@pytest.mark.asyncio
async def test_openai_no_tools_omits_tools_kwarg() -> None:
    client, mock_inner = _make_openai_client()
    mock_inner.chat.completions.create = AsyncMock(return_value=_openai_response(text="ok"))
    await client.complete(messages=[], tools=[])
    call_kwargs = mock_inner.chat.completions.create.call_args[1]
    assert "tools" not in call_kwargs


@pytest.mark.asyncio
async def test_openai_rate_limit_retry_succeeds() -> None:
    import openai as _openai
    client, mock_inner = _make_openai_client()
    mock_resp = MagicMock()
    mock_resp.status_code = 429
    mock_resp.headers = {}
    rate_err = _openai.RateLimitError("rate limited", response=mock_resp, body=None)
    mock_inner.chat.completions.create = AsyncMock(
        side_effect=[rate_err, _openai_response(text="ok after retry")]
    )
    with patch("src.llm.client.asyncio.sleep", new_callable=AsyncMock):
        result = await client.complete(messages=[], tools=[])
    assert result.text == "ok after retry"


@pytest.mark.asyncio
async def test_openai_rate_limit_exhausted_raises() -> None:
    import openai as _openai
    client, mock_inner = _make_openai_client()
    mock_resp = MagicMock()
    mock_resp.status_code = 429
    mock_resp.headers = {}
    rate_err = _openai.RateLimitError("rate limited", response=mock_resp, body=None)
    mock_inner.chat.completions.create = AsyncMock(side_effect=[rate_err, rate_err, rate_err])
    with patch("src.llm.client.asyncio.sleep", new_callable=AsyncMock):
        with pytest.raises(_openai.RateLimitError):
            await client.complete(messages=[], tools=[])


@pytest.mark.asyncio
async def test_openai_timeout_retry_succeeds() -> None:
    import openai as _openai
    client, mock_inner = _make_openai_client()
    mock_req = MagicMock()
    timeout_err = _openai.APITimeoutError(request=mock_req)
    mock_inner.chat.completions.create = AsyncMock(
        side_effect=[timeout_err, _openai_response(text="ok after timeout retry")]
    )
    with patch("src.llm.client.asyncio.sleep", new_callable=AsyncMock):
        result = await client.complete(messages=[], tools=[])
    assert result.text == "ok after timeout retry"


@pytest.mark.asyncio
async def test_openai_timeout_exhausted_raises() -> None:
    import openai as _openai
    client, mock_inner = _make_openai_client()
    mock_req = MagicMock()
    timeout_err = _openai.APITimeoutError(request=mock_req)
    mock_inner.chat.completions.create = AsyncMock(side_effect=[timeout_err, timeout_err, timeout_err])
    with patch("src.llm.client.asyncio.sleep", new_callable=AsyncMock):
        with pytest.raises(_openai.APITimeoutError):
            await client.complete(messages=[], tools=[])


@pytest.mark.asyncio
async def test_openai_api_error_raises_immediately() -> None:
    import openai as _openai
    client, mock_inner = _make_openai_client()
    mock_req = MagicMock()
    api_err = _openai.APIError("generic error", request=mock_req, body=None)
    mock_inner.chat.completions.create = AsyncMock(side_effect=api_err)
    with patch("src.llm.client.asyncio.sleep", new_callable=AsyncMock) as mock_sleep:
        with pytest.raises(_openai.APIError):
            await client.complete(messages=[], tools=[])
    mock_sleep.assert_not_called()


# ------------------------------------------------------------------ #
# AsyncAnthropicClient._transform_messages edge cases                  #
# ------------------------------------------------------------------ #

def test_transform_assistant_empty_content() -> None:
    """Assistant message with no content falls back to empty string."""
    client, _ = _make_anthropic_client()
    messages: list[dict[str, Any]] = [
        {"role": "assistant", "content": None},
    ]
    result = client._transform_messages(messages)
    assert result[0]["content"][0] == {"type": "text", "text": ""}


def test_transform_unknown_role_skipped() -> None:
    """Messages with unknown roles are skipped."""
    client, _ = _make_anthropic_client()
    messages: list[dict[str, Any]] = [
        {"role": "system", "content": "be helpful"},
        {"role": "user", "content": "hello"},
    ]
    result = client._transform_messages(messages)
    assert len(result) == 1
    assert result[0] == {"role": "user", "content": "hello"}


def test_transform_consecutive_tool_results_grouped() -> None:
    """Multiple consecutive tool messages collapse into one user block."""
    client, _ = _make_anthropic_client()
    messages: list[dict[str, Any]] = [
        {"role": "tool", "tool_call_id": "a", "content": "result_a"},
        {"role": "tool", "tool_call_id": "b", "content": "result_b"},
        {"role": "tool", "tool_call_id": "c", "content": "result_c"},
    ]
    result = client._transform_messages(messages)
    assert len(result) == 1
    assert result[0]["role"] == "user"
    assert len(result[0]["content"]) == 3
    assert result[0]["content"][2]["tool_use_id"] == "c"


# ------------------------------------------------------------------ #
# AsyncAnthropicClient.complete tests                                  #
# ------------------------------------------------------------------ #

@pytest.mark.asyncio
async def test_anthropic_text_response() -> None:
    client, mock_inner = _make_anthropic_client()
    mock_inner.messages.create = AsyncMock(return_value=_anthropic_text_response("Hello from Claude!"))
    result = await client.complete(messages=[], tools=[])
    assert result.stop_reason == "end_turn"
    assert result.text == "Hello from Claude!"
    assert result.tool_calls == []


@pytest.mark.asyncio
async def test_anthropic_tool_use_response() -> None:
    client, mock_inner = _make_anthropic_client()
    mock_inner.messages.create = AsyncMock(
        return_value=_anthropic_tool_response("tu1", "my_tool", {"key": "value"})
    )
    result = await client.complete(messages=[], tools=[])
    assert result.stop_reason == "tool_use"
    assert len(result.tool_calls) == 1
    assert result.tool_calls[0].name == "my_tool"
    assert result.tool_calls[0].input == {"key": "value"}


@pytest.mark.asyncio
async def test_anthropic_system_and_tools_passed() -> None:
    from src.types import ToolDefinition
    client, mock_inner = _make_anthropic_client()
    mock_inner.messages.create = AsyncMock(return_value=_anthropic_text_response("ok"))
    tool_def = ToolDefinition(
        name="echo",
        description="Echo",
        input_schema={"type": "object", "properties": {}},
    )
    await client.complete(messages=[], tools=[tool_def], system="Be helpful")
    call_kwargs = mock_inner.messages.create.call_args[1]
    assert call_kwargs["system"] == "Be helpful"
    assert len(call_kwargs["tools"]) == 1


@pytest.mark.asyncio
async def test_anthropic_rate_limit_retry_succeeds() -> None:
    import anthropic as _anthropic
    client, mock_inner = _make_anthropic_client()
    mock_resp = MagicMock()
    mock_resp.status_code = 429
    mock_resp.headers = {}
    rate_err = _anthropic.RateLimitError("rate limited", response=mock_resp, body=None)
    mock_inner.messages.create = AsyncMock(
        side_effect=[rate_err, _anthropic_text_response("ok after retry")]
    )
    with patch("src.llm.client.asyncio.sleep", new_callable=AsyncMock):
        result = await client.complete(messages=[], tools=[])
    assert result.text == "ok after retry"


@pytest.mark.asyncio
async def test_anthropic_timeout_retry_succeeds() -> None:
    import anthropic as _anthropic
    client, mock_inner = _make_anthropic_client()
    mock_req = MagicMock()
    timeout_err = _anthropic.APITimeoutError(request=mock_req)
    mock_inner.messages.create = AsyncMock(
        side_effect=[timeout_err, _anthropic_text_response("ok after timeout")]
    )
    with patch("src.llm.client.asyncio.sleep", new_callable=AsyncMock):
        result = await client.complete(messages=[], tools=[])
    assert result.text == "ok after timeout"
