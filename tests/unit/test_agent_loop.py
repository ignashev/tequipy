"""Unit tests for AgentLoop."""

from __future__ import annotations

from typing import Any

import pytest

from tests.conftest import (
    MockLLMClient,
    make_text_response,
    make_tool_response,
)
from src.agent.loop import AgentLoop
from src.tools.registry import ToolRegistry
from src.types import AgentContext, ToolDefinition, ToolCall


async def _echo_handler(args: dict[str, Any]) -> dict[str, Any]:
    return {"echo": args.get("text", "")}


@pytest.fixture
def simple_registry() -> ToolRegistry:
    reg = ToolRegistry()
    reg.register(
        "echo",
        ToolDefinition(
            name="echo",
            description="Echo text",
            input_schema={"type": "object", "properties": {"text": {"type": "string"}}},
        ),
        _echo_handler,
    )
    return reg


@pytest.mark.asyncio
async def test_simple_end_turn(simple_registry: ToolRegistry) -> None:
    """Agent returns text on end_turn."""
    responses = [make_text_response("Hello, world!")]
    llm = MockLLMClient(responses)
    agent = AgentLoop(llm=llm, registry=simple_registry, max_steps=5)  # type: ignore[arg-type]
    result = await agent.run("Say hello")
    assert "Hello, world!" in result


@pytest.mark.asyncio
async def test_tool_call_then_end_turn(simple_registry: ToolRegistry) -> None:
    """Agent calls tool then returns final answer."""
    responses = [
        make_tool_response("tu1", "echo", {"text": "world"}),
        make_text_response("Done!"),
    ]
    llm = MockLLMClient(responses)
    agent = AgentLoop(llm=llm, registry=simple_registry, max_steps=5)  # type: ignore[arg-type]
    result = await agent.run("Echo world")
    assert "Done!" in result


@pytest.mark.asyncio
async def test_max_steps_limit(simple_registry: ToolRegistry) -> None:
    """Agent returns step-limit message when loop runs too long."""
    tool_response = make_tool_response("tu1", "echo", {"text": "x"})
    responses = [tool_response, tool_response, tool_response]
    llm = MockLLMClient(responses)
    agent = AgentLoop(llm=llm, registry=simple_registry, max_steps=2)  # type: ignore[arg-type]
    result = await agent.run("Loop forever")
    assert "step limit" in result.lower() or "maximum" in result.lower()


@pytest.mark.asyncio
async def test_context_history_preserved(simple_registry: ToolRegistry) -> None:
    """Agent appends messages to existing context."""
    responses = [make_text_response("Response 1")]
    llm = MockLLMClient(responses)
    agent = AgentLoop(llm=llm, registry=simple_registry, max_steps=5)  # type: ignore[arg-type]
    context = AgentContext(system_prompt="test")
    await agent.run("First message", context=context)
    assert len(context.history) >= 2  # user message + assistant response


@pytest.mark.asyncio
async def test_ambiguous_prompt_no_tool_calls(simple_registry: ToolRegistry) -> None:
    """Agent asks for clarification without calling tools."""
    clarification = "Could you please clarify what you mean?"
    responses = [make_text_response(clarification)]
    llm = MockLLMClient(responses)
    agent = AgentLoop(llm=llm, registry=simple_registry, max_steps=5)  # type: ignore[arg-type]
    result = await agent.run("Send an update.")
    assert clarification in result
