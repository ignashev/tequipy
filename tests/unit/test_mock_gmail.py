"""Unit tests for MockGmail."""

from __future__ import annotations

import pytest

from src.mocks.base import MockError
from src.mocks.gmail_mock import MockGmail


def test_list_inbox(mock_gmail: MockGmail) -> None:
    result = mock_gmail.list_inbox()
    assert result["ok"] is True
    assert result["total"] >= 1
    assert all("inbox" in m["labels"] for m in result["messages"])


def test_send_email_success(mock_gmail: MockGmail) -> None:
    result = mock_gmail.send_email(
        to="alice@example.com",
        subject="Test Subject",
        body="Test body",
    )
    assert result["ok"] is True
    assert "id" in result
    assert "thread_id" in result


def test_send_email_persists(mock_gmail: MockGmail) -> None:
    mock_gmail.send_email(
        to="alice@example.com",
        subject="Unique subject xyz789",
        body="Unique body",
    )
    result = mock_gmail.search_threads("Unique subject xyz789")
    assert result["total"] >= 1


def test_send_email_multiple_recipients(mock_gmail: MockGmail) -> None:
    result = mock_gmail.send_email(
        to=["a@example.com", "b@example.com"],
        subject="Multi",
        body="Hello both",
    )
    assert result["ok"] is True


def test_send_email_empty_subject(mock_gmail: MockGmail) -> None:
    with pytest.raises(MockError) as exc_info:
        mock_gmail.send_email(to="a@example.com", subject="", body="body")
    assert exc_info.value.code == "invalid_request"


def test_send_email_empty_body(mock_gmail: MockGmail) -> None:
    with pytest.raises(MockError) as exc_info:
        mock_gmail.send_email(to="a@example.com", subject="Subject", body="")
    assert exc_info.value.code == "invalid_request"


def test_search_threads(mock_gmail: MockGmail) -> None:
    result = mock_gmail.search_threads("sprint")
    assert result["ok"] is True
    assert isinstance(result["threads"], list)


def test_search_threads_empty_query(mock_gmail: MockGmail) -> None:
    with pytest.raises(MockError) as exc_info:
        mock_gmail.search_threads("")
    assert exc_info.value.code == "invalid_request"


def test_get_thread_success(mock_gmail: MockGmail) -> None:
    result = mock_gmail.get_thread("THR001")
    assert result["ok"] is True
    assert result["thread_id"] == "THR001"
    assert len(result["messages"]) >= 1


def test_get_thread_not_found(mock_gmail: MockGmail) -> None:
    with pytest.raises(MockError) as exc_info:
        mock_gmail.get_thread("THR999")
    assert exc_info.value.code == "thread_not_found"
    assert exc_info.value.status == 404


def test_list_inbox_label_sent(mock_gmail: MockGmail) -> None:
    mock_gmail.send_email(
        to="bob@example.com",
        subject="Sent email test",
        body="This is a sent email",
    )
    result = mock_gmail.list_inbox(label="sent")
    assert result["ok"] is True
    assert result["total"] >= 1
    assert all("sent" in m["labels"] for m in result["messages"])


def test_send_email_empty_recipients(mock_gmail: MockGmail) -> None:
    with pytest.raises(MockError) as exc_info:
        mock_gmail.send_email(to=[], subject="Subject", body="Body")
    assert exc_info.value.code == "invalid_request"


def test_list_inbox_invalid_max_results(mock_gmail: MockGmail) -> None:
    with pytest.raises(MockError) as exc_info:
        mock_gmail.list_inbox(max_results=0)
    assert exc_info.value.code == "invalid_request"
