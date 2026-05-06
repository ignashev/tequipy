"""Shared fixtures for all tests."""

from __future__ import annotations

import asyncio
import shutil
from pathlib import Path
from typing import Any
from unittest.mock import AsyncMock, MagicMock

import pytest

from src.mocks.calendar_mock import MockCalendar
from src.mocks.figma_mock import MockFigma
from src.mocks.gmail_mock import MockGmail
from src.mocks.jira_mock import MockJira
from src.mocks.slack_mock import MockSlack
from src.tools.calendar_tools import register_calendar_tools
from src.tools.figma_tools import register_figma_tools
from src.tools.gmail_tools import register_gmail_tools
from src.tools.jira_tools import register_jira_tools
from src.tools.registry import ToolRegistry
from src.tools.slack_tools import register_slack_tools
from src.types import LLMResponse, ToolCall, ToolDefinition


def make_text_response(text: str) -> LLMResponse:
    """Create an LLMResponse that ends with text (no tool calls)."""
    return LLMResponse(
        stop_reason="end_turn",
        text=text,
        tool_calls=[],
        assistant_message={"role": "assistant", "content": text},
    )


def make_tool_response(
    tool_id: str, name: str, input_data: dict[str, Any]
) -> LLMResponse:
    """Create an LLMResponse with a single tool call."""
    tc = ToolCall(id=tool_id, name=name, input=input_data)
    import json
    return LLMResponse(
        stop_reason="tool_use",
        text="",
        tool_calls=[tc],
        assistant_message={
            "role": "assistant",
            "content": None,
            "tool_calls": [
                {
                    "id": tool_id,
                    "type": "function",
                    "function": {"name": name, "arguments": json.dumps(input_data)},
                }
            ],
        },
    )


def make_multi_tool_response(calls: list[tuple[str, str, dict[str, Any]]]) -> LLMResponse:
    """Create an LLMResponse with multiple tool calls.

    Each tuple is (tool_id, name, input_data).
    """
    import json
    tool_calls = [ToolCall(id=tid, name=n, input=inp) for tid, n, inp in calls]
    return LLMResponse(
        stop_reason="tool_use",
        text="",
        tool_calls=tool_calls,
        assistant_message={
            "role": "assistant",
            "content": None,
            "tool_calls": [
                {
                    "id": tid,
                    "type": "function",
                    "function": {"name": n, "arguments": json.dumps(inp)},
                }
                for tid, n, inp in calls
            ],
        },
    )


class MockLLMClient:
    """Replays a scripted list of LLMResponse objects."""

    def __init__(self, responses: list[LLMResponse]) -> None:
        self._responses = iter(responses)

    async def complete(
        self,
        messages: list[dict[str, Any]],
        tools: list[ToolDefinition],
        system: str = "",
        max_tokens: int = 4096,
    ) -> LLMResponse:
        return next(self._responses)


@pytest.fixture
def tmp_data_dir(tmp_path: Path) -> str:
    """Provide a temporary data directory pre-seeded from real seed files."""
    return str(tmp_path)


@pytest.fixture
def mock_slack(tmp_data_dir: str) -> MockSlack:
    return MockSlack(tmp_data_dir)


@pytest.fixture
def mock_calendar(tmp_data_dir: str) -> MockCalendar:
    return MockCalendar(tmp_data_dir)


@pytest.fixture
def mock_jira(tmp_data_dir: str) -> MockJira:
    return MockJira(tmp_data_dir)


@pytest.fixture
def mock_gmail(tmp_data_dir: str) -> MockGmail:
    return MockGmail(tmp_data_dir)


@pytest.fixture
def mock_figma(tmp_data_dir: str) -> MockFigma:
    return MockFigma(tmp_data_dir)


@pytest.fixture
def registry(
    mock_slack: MockSlack,
    mock_calendar: MockCalendar,
    mock_jira: MockJira,
    mock_gmail: MockGmail,
    mock_figma: MockFigma,
) -> ToolRegistry:
    """Fully wired registry with all mocks."""
    reg = ToolRegistry()
    register_slack_tools(reg, mock_slack)
    register_calendar_tools(reg, mock_calendar)
    register_jira_tools(reg, mock_jira)
    register_gmail_tools(reg, mock_gmail)
    register_figma_tools(reg, mock_figma)
    return reg
