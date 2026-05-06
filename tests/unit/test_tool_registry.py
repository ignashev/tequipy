"""Unit tests for ToolRegistry."""

from __future__ import annotations

import asyncio
from typing import Any

import pytest

from src.tools.registry import ToolRegistry
from src.types import ToolCall, ToolDefinition


async def _ok_handler(args: dict[str, Any]) -> dict[str, Any]:
    return {"result": "ok", "args": args}


async def _failing_handler(args: dict[str, Any]) -> None:
    raise ValueError("Something went wrong")


@pytest.fixture
def registry() -> ToolRegistry:
    reg = ToolRegistry()
    reg.register(
        "test_tool",
        ToolDefinition(
            name="test_tool",
            description="A test tool",
            input_schema={"type": "object", "properties": {"x": {"type": "string"}}},
        ),
        _ok_handler,
    )
    reg.register(
        "failing_tool",
        ToolDefinition(
            name="failing_tool",
            description="Always fails",
            input_schema={"type": "object", "properties": {}},
        ),
        _failing_handler,
    )
    return reg


@pytest.mark.asyncio
async def test_execute_success(registry: ToolRegistry) -> None:
    call = ToolCall(id="tc1", name="test_tool", input={"x": "hello"})
    result = await registry.execute(call)
    assert not result.is_error
    assert "ok" in result.content


@pytest.mark.asyncio
async def test_execute_error_handling(registry: ToolRegistry) -> None:
    call = ToolCall(id="tc2", name="failing_tool", input={})
    result = await registry.execute(call)
    assert result.is_error
    assert "Something went wrong" in result.content


@pytest.mark.asyncio
async def test_execute_unknown_tool(registry: ToolRegistry) -> None:
    call = ToolCall(id="tc3", name="unknown_tool", input={})
    result = await registry.execute(call)
    assert result.is_error
    assert "Unknown tool" in result.content


@pytest.mark.asyncio
async def test_execute_all_concurrent(registry: ToolRegistry) -> None:
    calls = [
        ToolCall(id=f"tc{i}", name="test_tool", input={"x": f"val{i}"})
        for i in range(5)
    ]
    results = await registry.execute_all(calls)
    assert len(results) == 5
    assert all(not r.is_error for r in results)


def test_get_definitions(registry: ToolRegistry) -> None:
    defs = registry.get_definitions()
    names = {d.name for d in defs}
    assert "test_tool" in names
    assert "failing_tool" in names


def test_tool_definition_to_claude_tool() -> None:
    td = ToolDefinition(
        name="my_tool",
        description="desc",
        input_schema={"type": "object", "properties": {}},
    )
    claude = td.to_claude_tool()
    assert claude["name"] == "my_tool"
    assert claude["description"] == "desc"
    assert "input_schema" in claude


def test_tool_definition_to_openai_tool() -> None:
    td = ToolDefinition(
        name="my_tool",
        description="desc",
        input_schema={"type": "object", "properties": {}},
    )
    openai = td.to_openai_tool()
    assert openai["type"] == "function"
    assert openai["function"]["name"] == "my_tool"
    assert openai["function"]["description"] == "desc"
    assert "parameters" in openai["function"]


def test_get_settings_returns_settings() -> None:
    from src.config import Settings, get_settings
    s = get_settings()
    assert isinstance(s, Settings)
    assert s.max_steps > 0
