"""Unit tests for AgentLoop and shared types."""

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
from src.types import AgentContext, LLMResponse, ToolCall, ToolDefinition, ToolResult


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
    agent = AgentLoop(llm=llm, registry=simple_registry, max_steps=5)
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
    agent = AgentLoop(llm=llm, registry=simple_registry, max_steps=5)
    result = await agent.run("Echo world")
    assert "Done!" in result


@pytest.mark.asyncio
async def test_max_steps_limit(simple_registry: ToolRegistry) -> None:
    """Agent returns step-limit message when loop runs too long."""
    tool_response = make_tool_response("tu1", "echo", {"text": "x"})
    responses = [tool_response, tool_response, tool_response]
    llm = MockLLMClient(responses)
    agent = AgentLoop(llm=llm, registry=simple_registry, max_steps=2)
    result = await agent.run("Loop forever")
    assert "step limit" in result.lower() or "maximum" in result.lower()


@pytest.mark.asyncio
async def test_context_history_preserved(simple_registry: ToolRegistry) -> None:
    """Agent appends messages to existing context."""
    responses = [make_text_response("Response 1")]
    llm = MockLLMClient(responses)
    agent = AgentLoop(llm=llm, registry=simple_registry, max_steps=5)
    context = AgentContext(system_prompt="test")
    await agent.run("First message", context=context)
    assert len(context.history) >= 2  # user message + assistant response


@pytest.mark.asyncio
async def test_ambiguous_prompt_no_tool_calls(simple_registry: ToolRegistry) -> None:
    """Agent asks for clarification without calling tools."""
    clarification = "Could you please clarify what you mean?"
    responses = [make_text_response(clarification)]
    llm = MockLLMClient(responses)
    agent = AgentLoop(llm=llm, registry=simple_registry, max_steps=5)
    result = await agent.run("Send an update.")
    assert clarification in result


@pytest.mark.asyncio
async def test_action_summary_appended_after_tool_call(simple_registry: ToolRegistry) -> None:
    """Result includes 'Actions taken:' with the tool name after a tool call."""
    responses = [
        make_tool_response("tu1", "echo", {"text": "ping"}),
        make_text_response("Echoed."),
    ]
    llm = MockLLMClient(responses)
    agent = AgentLoop(llm=llm, registry=simple_registry, max_steps=5)
    result = await agent.run("Echo ping")
    assert "Actions taken:" in result
    assert "echo" in result


@pytest.mark.asyncio
async def test_unexpected_stop_reason_returns_message(simple_registry: ToolRegistry) -> None:
    """Unexpected stop_reason falls through to the warning branch and returns text."""
    unknown_response = LLMResponse(
        stop_reason="unknown_reason",
        text="partial text",
        tool_calls=[],
        assistant_message={"role": "assistant", "content": "partial text"},
    )
    llm = MockLLMClient([unknown_response])
    agent = AgentLoop(llm=llm, registry=simple_registry, max_steps=5)
    result = await agent.run("Do something")
    assert "partial text" in result or "unknown_reason" in result


# ------------------------------------------------------------------ #
# types.py — coverage for to_claude_result, add_assistant_message,   #
# and reset                                                           #
# ------------------------------------------------------------------ #

def test_tool_result_to_claude_result() -> None:
    """to_claude_result returns the correct Anthropic-format dict."""
    r = ToolResult(tool_use_id="tu1", content="hello", is_error=False)
    d = r.to_claude_result()
    assert d["type"] == "tool_result"
    assert d["tool_use_id"] == "tu1"
    assert d["content"] == "hello"
    assert d["is_error"] is False


def test_tool_result_to_claude_result_error_flag() -> None:
    r = ToolResult(tool_use_id="tu2", content="oops", is_error=True)
    d = r.to_claude_result()
    assert d["is_error"] is True


def test_agent_context_add_assistant_message() -> None:
    ctx = AgentContext(system_prompt="test")
    ctx.add_assistant_message("Hello from assistant")
    assert ctx.history[-1] == {"role": "assistant", "content": "Hello from assistant"}


def test_agent_context_reset() -> None:
    ctx = AgentContext(system_prompt="test")
    ctx.add_user_message("hi")
    ctx.step_count = 3
    ctx.reset()
    assert ctx.history == []
    assert ctx.step_count == 0
