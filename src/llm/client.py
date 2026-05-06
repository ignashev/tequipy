"""LLM clients for multiple providers with a factory function."""

from __future__ import annotations

import asyncio
import json
import logging
from typing import Any

import openai

from src.types import LLMResponse, ToolCall, ToolDefinition

logger = logging.getLogger(__name__)


class AsyncOpenAICompatibleClient:
    """Async wrapper around any OpenAI-compatible API (LM Studio, Ollama, OpenAI)."""

    def __init__(self, base_url: str | None, model: str, api_key: str = "no-key") -> None:
        kwargs: dict[str, Any] = {"api_key": api_key}
        if base_url is not None:
            kwargs["base_url"] = base_url
        self._client = openai.AsyncOpenAI(**kwargs, timeout=30.0)
        self._model = model

    async def complete(
        self,
        messages: list[dict[str, Any]],
        tools: list[ToolDefinition],
        system: str = "",
        max_tokens: int = 4096,
    ) -> LLMResponse:
        """Send messages and return a normalised LLMResponse.

        Retries up to 2 times with exponential backoff (2 s, 4 s).
        """
        openai_tools = [t.to_openai_tool() for t in tools]

        full_messages: list[dict[str, Any]] = []
        if system:
            full_messages.append({"role": "system", "content": system})
        full_messages.extend(messages)

        kwargs: dict[str, Any] = {
            "model": self._model,
            "max_tokens": max_tokens,
            "messages": full_messages,
        }
        if tools:
            kwargs["tools"] = openai_tools

        logger.debug(
            "Sending request",
            extra={"model": self._model, "message_count": len(full_messages), "tool_count": len(tools)},
        )

        for attempt in range(3):
            try:
                response = await self._client.chat.completions.create(**kwargs)
                msg = response.choices[0].message
                finish_reason = response.choices[0].finish_reason

                if finish_reason == "tool_calls":
                    stop_reason = "tool_use"
                else:
                    stop_reason = "end_turn"

                text = msg.content or ""

                tool_calls: list[ToolCall] = []
                if msg.tool_calls:
                    for tc in msg.tool_calls:
                        tool_calls.append(
                            ToolCall(
                                id=tc.id,
                                name=tc.function.name,
                                input=json.loads(tc.function.arguments),
                            )
                        )

                if tool_calls:
                    assistant_message: dict[str, Any] = {
                        "role": "assistant",
                        "content": None,
                        "tool_calls": [
                            {
                                "id": tc.id,
                                "type": "function",
                                "function": {
                                    "name": tc.function.name,
                                    "arguments": tc.function.arguments,
                                },
                            }
                            for tc in msg.tool_calls
                        ],
                    }
                else:
                    assistant_message = {"role": "assistant", "content": text}

                logger.debug(
                    "Received response",
                    extra={"stop_reason": stop_reason, "tool_calls": len(tool_calls)},
                )
                return LLMResponse(
                    stop_reason=stop_reason,
                    text=text,
                    tool_calls=tool_calls,
                    assistant_message=assistant_message,
                )

            except openai.RateLimitError:
                if attempt < 2:
                    logger.warning("Rate limited, retrying...")
                    await asyncio.sleep(2 * (attempt + 1))
                else:
                    logger.error("Rate limit exceeded after retries.")
                    raise
            except openai.APITimeoutError:
                if attempt < 2:
                    logger.warning("API timeout, retrying...")
                    await asyncio.sleep(2 * (attempt + 1))
                else:
                    logger.error("API timeout after retries.")
                    raise
            except openai.APIError as exc:
                logger.error(f"API error: {exc}")
                raise

        raise RuntimeError("Unexpected exit from retry loop")


# Backward-compat alias
AsyncLMStudioClient = AsyncOpenAICompatibleClient


class AsyncAnthropicClient:
    """Async wrapper around the Anthropic API.

    Accepts OpenAI-format message history and transforms it to Anthropic format
    internally so AgentLoop needs no changes.
    """

    def __init__(self, api_key: str, model: str) -> None:
        import anthropic
        self._client = anthropic.AsyncAnthropic(api_key=api_key, timeout=30.0)
        self._model = model

    def _transform_messages(
        self, messages: list[dict[str, Any]]
    ) -> list[dict[str, Any]]:
        """Convert OpenAI-format messages to Anthropic format."""
        result: list[dict[str, Any]] = []
        i = 0
        while i < len(messages):
            msg = messages[i]
            role = msg["role"]

            if role == "assistant":
                if msg.get("tool_calls"):
                    content = [
                        {
                            "type": "tool_use",
                            "id": tc["id"],
                            "name": tc["function"]["name"],
                            "input": json.loads(tc["function"]["arguments"]),
                        }
                        for tc in msg["tool_calls"]
                    ]
                else:
                    content = [{"type": "text", "text": msg.get("content") or ""}]
                result.append({"role": "assistant", "content": content})
                i += 1

            elif role == "tool":
                # Group consecutive tool results into one user message
                tool_results = []
                while i < len(messages) and messages[i]["role"] == "tool":
                    m = messages[i]
                    tool_results.append(
                        {
                            "type": "tool_result",
                            "tool_use_id": m["tool_call_id"],
                            "content": m["content"],
                        }
                    )
                    i += 1
                result.append({"role": "user", "content": tool_results})

            elif role == "user":
                result.append({"role": "user", "content": msg["content"]})
                i += 1

            else:
                # Skip unknown roles (e.g. system — handled separately)
                i += 1

        return result

    async def complete(
        self,
        messages: list[dict[str, Any]],
        tools: list[ToolDefinition],
        system: str = "",
        max_tokens: int = 4096,
    ) -> LLMResponse:
        """Send messages to Anthropic and return a normalised LLMResponse."""
        import anthropic

        anthropic_messages = self._transform_messages(messages)
        anthropic_tools = [t.to_claude_tool() for t in tools]

        kwargs: dict[str, Any] = {
            "model": self._model,
            "max_tokens": max_tokens,
            "messages": anthropic_messages,
        }
        if system:
            kwargs["system"] = system
        if tools:
            kwargs["tools"] = anthropic_tools

        logger.debug(
            "Sending request to Anthropic",
            extra={"model": self._model, "message_count": len(anthropic_messages), "tool_count": len(tools)},
        )

        for attempt in range(3):
            try:
                response = await self._client.messages.create(**kwargs)
                break
            except anthropic.RateLimitError:
                if attempt < 2:
                    logger.warning("Rate limited by Anthropic, retrying...")
                    await asyncio.sleep(2 * (attempt + 1))
                else:
                    logger.error("Rate limit exceeded after retries.")
                    raise
            except anthropic.APITimeoutError:
                if attempt < 2:
                    logger.warning("Anthropic API timeout, retrying...")
                    await asyncio.sleep(2 * (attempt + 1))
                else:
                    logger.error("API timeout after retries.")
                    raise
        else:
            raise RuntimeError("Unexpected exit from retry loop")

        stop_reason = "tool_use" if response.stop_reason == "tool_use" else "end_turn"

        # Extract text and tool calls from response blocks
        text = ""
        tool_calls: list[ToolCall] = []
        openai_tool_calls = []

        for block in response.content:
            if block.type == "text":
                text = block.text
            elif block.type == "tool_use":
                tool_calls.append(ToolCall(id=block.id, name=block.name, input=block.input))
                openai_tool_calls.append(
                    {
                        "id": block.id,
                        "type": "function",
                        "function": {
                            "name": block.name,
                            "arguments": json.dumps(block.input),
                        },
                    }
                )

        # Build assistant_message in OpenAI format for history storage
        if tool_calls:
            assistant_message: dict[str, Any] = {
                "role": "assistant",
                "content": None,
                "tool_calls": openai_tool_calls,
            }
        else:
            assistant_message = {"role": "assistant", "content": text}

        logger.debug(
            "Received response from Anthropic",
            extra={"stop_reason": stop_reason, "tool_calls": len(tool_calls)},
        )

        return LLMResponse(
            stop_reason=stop_reason,
            text=text,
            tool_calls=tool_calls,
            assistant_message=assistant_message,
        )


def create_llm_client(settings: Any) -> AsyncOpenAICompatibleClient | AsyncAnthropicClient:
    """Factory: create the appropriate LLM client based on settings.llm_provider."""
    provider = settings.llm_provider.lower()
    if provider == "lmstudio":
        return AsyncOpenAICompatibleClient(
            base_url=settings.lm_studio_base_url,
            model=settings.lm_studio_model,
            api_key="lm-studio",
        )
    elif provider == "ollama":
        return AsyncOpenAICompatibleClient(
            base_url=settings.ollama_base_url,
            model=settings.ollama_model,
            api_key="ollama",
        )
    elif provider == "openai":
        return AsyncOpenAICompatibleClient(
            base_url=None,
            model=settings.openai_model,
            api_key=settings.openai_api_key,
        )
    elif provider == "anthropic":
        return AsyncAnthropicClient(
            api_key=settings.anthropic_api_key,
            model=settings.anthropic_model,
        )
    else:
        raise ValueError(
            f"Unknown LLM_PROVIDER: {provider!r}. Choose: lmstudio, ollama, openai, anthropic"
        )
