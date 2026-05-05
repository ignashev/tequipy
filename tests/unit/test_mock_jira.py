"""Unit tests for MockJira."""

from __future__ import annotations

import pytest

from src.mocks.base import MockError
from src.mocks.jira_mock import MockJira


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
