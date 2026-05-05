"""Unit tests for utility tools."""

from __future__ import annotations

import json

import pytest

from src.tools.registry import ToolRegistry
from src.tools.utility_tools import register_utility_tools
from src.types import ToolCall


@pytest.fixture
def utility_registry() -> ToolRegistry:
    reg = ToolRegistry()
    register_utility_tools(reg)
    return reg


@pytest.mark.asyncio
async def test_get_current_date_returns_expected_keys(utility_registry: ToolRegistry) -> None:
    call = ToolCall(id="tc1", name="get_current_date", input={})
    result = await utility_registry.execute(call)
    assert not result.is_error
    data = json.loads(result.content)
    assert "date" in data
    assert "time" in data
    assert "datetime" in data
    assert "weekday" in data


@pytest.mark.asyncio
async def test_get_current_date_format(utility_registry: ToolRegistry) -> None:
    call = ToolCall(id="tc2", name="get_current_date", input={})
    result = await utility_registry.execute(call)
    data = json.loads(result.content)
    # date must be YYYY-MM-DD
    parts = data["date"].split("-")
    assert len(parts) == 3 and len(parts[0]) == 4
    # weekday must be a real day name
    assert data["weekday"] in {
        "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"
    }
