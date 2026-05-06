"""Unit tests for MockJira."""

from __future__ import annotations

import pytest

from src.mocks.base import MockError
from src.mocks.jira_mock import MockJira
from src.tools.registry import ToolRegistry
from src.types import ToolCall


def test_list_issues(mock_jira: MockJira) -> None:
    result = mock_jira.list_issues()
    assert result["ok"] is True
    assert result["total"] >= 2


def test_create_issue_success(mock_jira: MockJira) -> None:
    result = mock_jira.create_issue(title="Fix login bug", description="Users can't log in")
    assert result["ok"] is True
    assert result["issue"]["title"] == "Fix login bug"
    assert result["issue"]["status"] == "Open"
    assert result["issue"]["id"].startswith("PROJ-")


def test_create_issue_persists(mock_jira: MockJira) -> None:
    mock_jira.create_issue(title="Persistent Bug")
    result = mock_jira.list_issues()
    assert any(i["title"] == "Persistent Bug" for i in result["issues"])


def test_create_issue_empty_title(mock_jira: MockJira) -> None:
    with pytest.raises(MockError) as exc_info:
        mock_jira.create_issue(title="")
    assert exc_info.value.code == "invalid_request"


def test_create_issue_invalid_priority(mock_jira: MockJira) -> None:
    with pytest.raises(MockError) as exc_info:
        mock_jira.create_issue(title="Test", priority="SuperUrgent")
    assert exc_info.value.code == "invalid_priority"


def test_get_issue_success(mock_jira: MockJira) -> None:
    result = mock_jira.get_issue("PROJ-1")
    assert result["ok"] is True
    assert result["issue"]["id"] == "PROJ-1"


def test_get_issue_not_found(mock_jira: MockJira) -> None:
    with pytest.raises(MockError) as exc_info:
        mock_jira.get_issue("PROJ-999")
    assert exc_info.value.code == "issue_not_found"
    assert exc_info.value.status == 404


def test_assign_issue(mock_jira: MockJira) -> None:
    result = mock_jira.assign_issue("PROJ-2", "alice")
    assert result["ok"] is True
    assert result["issue"]["assignee"] == "alice"


def test_assign_issue_not_found(mock_jira: MockJira) -> None:
    with pytest.raises(MockError) as exc_info:
        mock_jira.assign_issue("PROJ-999", "alice")
    assert exc_info.value.code == "issue_not_found"


def test_update_status_success(mock_jira: MockJira) -> None:
    result = mock_jira.update_status("PROJ-1", "Done")
    assert result["ok"] is True
    assert result["issue"]["status"] == "Done"


def test_update_status_invalid(mock_jira: MockJira) -> None:
    with pytest.raises(MockError) as exc_info:
        mock_jira.update_status("PROJ-1", "Flying")
    assert exc_info.value.code == "invalid_status"


def test_list_issues_filtered_by_assignee(mock_jira: MockJira) -> None:
    result = mock_jira.list_issues(assignee="bob")
    assert all(i["assignee"] == "bob" for i in result["issues"])


def test_list_issues_filtered_by_status(mock_jira: MockJira) -> None:
    result = mock_jira.list_issues(status="Open")
    assert all(i["status"] == "Open" for i in result["issues"])


def test_assign_issue_empty_assignee(mock_jira: MockJira) -> None:
    with pytest.raises(MockError) as exc_info:
        mock_jira.assign_issue("PROJ-1", "")
    assert exc_info.value.code == "invalid_request"


def test_update_status_issue_not_found(mock_jira: MockJira) -> None:
    with pytest.raises(MockError) as exc_info:
        mock_jira.update_status("PROJ-999", "Open")
    assert exc_info.value.code == "issue_not_found"


def test_list_issues_filtered_by_project_key(mock_jira: MockJira) -> None:
    result = mock_jira.list_issues(project_key="PROJ")
    assert result["ok"] is True
    assert all(i["id"].startswith("PROJ") for i in result["issues"])


# ------------------------------------------------------------------ #
# Via-registry tests (exercise tool handler bodies)                   #
# ------------------------------------------------------------------ #

@pytest.mark.asyncio
async def test_jira_create_issue_via_registry(registry: ToolRegistry) -> None:
    call = ToolCall(id="tc1", name="jira_create_issue", input={"title": "Registry test issue"})
    result = await registry.execute(call)
    assert not result.is_error
    assert "Registry test issue" in result.content


@pytest.mark.asyncio
async def test_jira_get_issue_via_registry(registry: ToolRegistry) -> None:
    call = ToolCall(id="tc2", name="jira_get_issue", input={"issue_id": "PROJ-1"})
    result = await registry.execute(call)
    assert not result.is_error
    assert "PROJ-1" in result.content


@pytest.mark.asyncio
async def test_jira_update_status_via_registry(registry: ToolRegistry) -> None:
    call = ToolCall(id="tc3", name="jira_update_status", input={"issue_id": "PROJ-1", "status": "Done"})
    result = await registry.execute(call)
    assert not result.is_error
    assert "Done" in result.content


@pytest.mark.asyncio
async def test_jira_list_issues_via_registry(registry: ToolRegistry) -> None:
    call = ToolCall(id="tc4", name="jira_list_issues", input={})
    result = await registry.execute(call)
    assert not result.is_error
    assert "issues" in result.content
