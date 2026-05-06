"""Unit tests for MockFigma."""

from __future__ import annotations

import pytest

from src.mocks.base import MockError
from src.mocks.figma_mock import MockFigma
from src.tools.registry import ToolRegistry
from src.types import ToolCall


def test_get_file_info_success(mock_figma: MockFigma) -> None:
    result = mock_figma.get_file_info("FIG001")
    assert result["ok"] is True
    assert result["file"]["name"] == "Design System v2"
    assert result["file"]["version"] == "42"


def test_get_file_info_not_found(mock_figma: MockFigma) -> None:
    with pytest.raises(MockError) as exc_info:
        mock_figma.get_file_info("NONEXISTENT")
    assert exc_info.value.code == "file_not_found"
    assert exc_info.value.status == 404


def test_list_comments_success(mock_figma: MockFigma) -> None:
    result = mock_figma.list_comments("FIG001")
    assert result["ok"] is True
    assert result["total"] >= 1
    assert result["comments"][0]["user"] == "alice"


def test_list_comments_empty_file(mock_figma: MockFigma) -> None:
    result = mock_figma.list_comments("FIG002")
    assert result["ok"] is True
    assert result["total"] == 0
    assert result["comments"] == []


def test_list_comments_not_found(mock_figma: MockFigma) -> None:
    with pytest.raises(MockError) as exc_info:
        mock_figma.list_comments("NONEXISTENT")
    assert exc_info.value.code == "file_not_found"


def test_add_comment_success(mock_figma: MockFigma) -> None:
    result = mock_figma.add_comment("FIG001", "Nice design!")
    assert result["ok"] is True
    assert result["comment"]["message"] == "Nice design!"
    assert result["comment"]["id"].startswith("CMT")
    assert result["comment"]["file_id"] == "FIG001"


def test_add_comment_persists(mock_figma: MockFigma) -> None:
    mock_figma.add_comment("FIG002", "First comment")
    result = mock_figma.list_comments("FIG002")
    assert result["total"] == 1
    assert result["comments"][0]["message"] == "First comment"


def test_add_comment_empty_message_raises(mock_figma: MockFigma) -> None:
    with pytest.raises(MockError) as exc_info:
        mock_figma.add_comment("FIG001", "")
    assert exc_info.value.code == "invalid_request"


def test_add_comment_file_not_found(mock_figma: MockFigma) -> None:
    with pytest.raises(MockError) as exc_info:
        mock_figma.add_comment("NONEXISTENT", "hello")
    assert exc_info.value.code == "file_not_found"


# ------------------------------------------------------------------ #
# Via-registry tests (exercise tool handler bodies)                   #
# ------------------------------------------------------------------ #

@pytest.mark.asyncio
async def test_figma_get_file_info_via_registry(registry: ToolRegistry) -> None:
    call = ToolCall(id="tc1", name="figma_get_file_info", input={"file_id": "FIG001"})
    result = await registry.execute(call)
    assert not result.is_error
    assert "Design System" in result.content


@pytest.mark.asyncio
async def test_figma_add_comment_via_registry(registry: ToolRegistry) -> None:
    call = ToolCall(id="tc2", name="figma_add_comment", input={"file_id": "FIG001", "message": "Looks great!"})
    result = await registry.execute(call)
    assert not result.is_error
    assert "Looks great!" in result.content


@pytest.mark.asyncio
async def test_figma_list_comments_via_registry(registry: ToolRegistry) -> None:
    call = ToolCall(id="tc3", name="figma_list_comments", input={"file_id": "FIG001"})
    result = await registry.execute(call)
    assert not result.is_error
    assert "FIG001" in result.content
