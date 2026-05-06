"""Unit tests for MockSlack."""

from __future__ import annotations

import os

import pytest

from src.mocks.base import MockError
from src.mocks.slack_mock import MockSlack
from src.tools.registry import ToolRegistry
from src.types import ToolCall


def test_list_channels(mock_slack: MockSlack) -> None:
    result = mock_slack.list_channels()
    assert result["ok"] is True
    assert len(result["channels"]) >= 1
    assert all("name" in c for c in result["channels"])


def test_send_message_success(mock_slack: MockSlack) -> None:
    result = mock_slack.send_message("#general", "Hello World")
    assert result["ok"] is True
    assert "ts" in result


def test_send_message_channel_with_hash(mock_slack: MockSlack) -> None:
    result = mock_slack.send_message("#engineering", "Deploy done")
    assert result["ok"] is True


def test_send_message_channel_without_hash(mock_slack: MockSlack) -> None:
    result = mock_slack.send_message("general", "Hello")
    assert result["ok"] is True


def test_send_message_invalid_channel(mock_slack: MockSlack) -> None:
    with pytest.raises(MockError) as exc_info:
        mock_slack.send_message("#nonexistent", "Hello")
    assert exc_info.value.code == "channel_not_found"
    assert exc_info.value.status == 404


def test_send_message_empty_text(mock_slack: MockSlack) -> None:
    with pytest.raises(MockError) as exc_info:
        mock_slack.send_message("#general", "")
    assert exc_info.value.code == "invalid_request"


def test_send_message_persists(mock_slack: MockSlack) -> None:
    """Message sent should be visible in later search."""
    mock_slack.send_message("#general", "unique-message-xyz-123")
    result = mock_slack.search_messages("unique-message-xyz-123")
    assert result["total"] >= 1
    assert any("unique-message-xyz-123" in m["text"] for m in result["messages"])


def test_search_messages(mock_slack: MockSlack) -> None:
    result = mock_slack.search_messages("deploy")
    assert result["ok"] is True
    assert isinstance(result["messages"], list)


def test_search_messages_empty_query(mock_slack: MockSlack) -> None:
    with pytest.raises(MockError) as exc_info:
        mock_slack.search_messages("")
    assert exc_info.value.code == "invalid_request"


def test_get_user_success(mock_slack: MockSlack) -> None:
    result = mock_slack.get_user("alice")
    assert result["ok"] is True
    assert result["user"]["name"] == "alice"


def test_get_user_not_found(mock_slack: MockSlack) -> None:
    with pytest.raises(MockError) as exc_info:
        mock_slack.get_user("nobody")
    assert exc_info.value.code == "user_not_found"


def test_error_injection_rate_limit(mock_slack: MockSlack, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("MOCK_ERROR_MODE", "rate_limit")
    with pytest.raises(MockError) as exc_info:
        mock_slack.list_channels()
    assert exc_info.value.status == 429


def test_error_injection_timeout(mock_slack: MockSlack, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("MOCK_ERROR_MODE", "timeout")
    with pytest.raises(MockError) as exc_info:
        mock_slack.list_channels()
    assert exc_info.value.status == 408
    assert exc_info.value.code == "timeout"


def test_error_injection_server_error(mock_slack: MockSlack, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("MOCK_ERROR_MODE", "server_error")
    with pytest.raises(MockError) as exc_info:
        mock_slack.list_channels()
    assert exc_info.value.status == 500
    assert exc_info.value.code == "internal_error"


# ------------------------------------------------------------------ #
# Via-registry tests (exercise tool handler bodies)                   #
# ------------------------------------------------------------------ #

@pytest.mark.asyncio
async def test_slack_send_message_via_registry(registry: ToolRegistry) -> None:
    call = ToolCall(id="tc_send", name="slack_send_message", input={"channel": "#general", "text": "Hello registry!"})
    result = await registry.execute(call)
    assert not result.is_error
    assert "ok" in result.content


@pytest.mark.asyncio
async def test_slack_list_channels_via_registry(registry: ToolRegistry) -> None:
    call = ToolCall(id="tc_list", name="slack_list_channels", input={})
    result = await registry.execute(call)
    assert not result.is_error
    assert "general" in result.content


@pytest.mark.asyncio
async def test_slack_search_messages_via_registry(registry: ToolRegistry) -> None:
    call = ToolCall(id="tc_search", name="slack_search_messages", input={"query": "sprint"})
    result = await registry.execute(call)
    assert not result.is_error
    assert "sprint" in result.content.lower()


@pytest.mark.asyncio
async def test_get_user_via_tool(registry: ToolRegistry) -> None:
    call = ToolCall(id="tc_get_user", name="slack_get_user", input={"username": "alice"})
    result = await registry.execute(call)
    assert not result.is_error
    assert "alice" in result.content


@pytest.mark.asyncio
async def test_get_user_via_tool_not_found(registry: ToolRegistry) -> None:
    call = ToolCall(id="tc_get_user_nf", name="slack_get_user", input={"username": "nobody"})
    result = await registry.execute(call)
    assert result.is_error
    assert "nobody" in result.content
