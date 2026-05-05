"""Unit tests for MockCalendar."""

from __future__ import annotations

import pytest

from src.mocks.base import MockError
from src.mocks.calendar_mock import MockCalendar


def test_list_events_all(mock_calendar: MockCalendar) -> None:
    result = mock_calendar.list_events()
    assert result["ok"] is True
    assert result["count"] >= 1


def test_list_events_time_filter(mock_calendar: MockCalendar) -> None:
    result = mock_calendar.list_events(
        time_min="2026-05-05T00:00:00",
        time_max="2026-05-05T23:59:59",
    )
    assert result["ok"] is True
    # Sprint Planning is on 2026-05-05
    assert any("Sprint" in e["title"] for e in result["events"])


def test_create_event_success(mock_calendar: MockCalendar) -> None:
    result = mock_calendar.create_event(
        title="Test Meeting",
        start="2026-05-08T10:00:00",
        end="2026-05-08T11:00:00",
        attendees=["test@example.com"],
    )
    assert result["ok"] is True
    assert result["event"]["title"] == "Test Meeting"
    assert result["event"]["id"].startswith("EVT")


def test_create_event_persists(mock_calendar: MockCalendar) -> None:
    mock_calendar.create_event(
        title="Persisted Event",
        start="2026-05-09T09:00:00",
        end="2026-05-09T10:00:00",
    )
    events = mock_calendar.list_events()["events"]
    assert any(e["title"] == "Persisted Event" for e in events)


def test_create_event_invalid_time_format(mock_calendar: MockCalendar) -> None:
    with pytest.raises(MockError) as exc_info:
        mock_calendar.create_event(
            title="Bad Event",
            start="not-a-date",
            end="2026-05-08T11:00:00",
        )
    assert exc_info.value.code == "invalid_time_format"


def test_create_event_end_before_start(mock_calendar: MockCalendar) -> None:
    with pytest.raises(MockError) as exc_info:
        mock_calendar.create_event(
            title="Bad Event",
            start="2026-05-08T11:00:00",
            end="2026-05-08T10:00:00",
        )
    assert exc_info.value.code == "invalid_request"


def test_create_event_empty_title(mock_calendar: MockCalendar) -> None:
    with pytest.raises(MockError) as exc_info:
        mock_calendar.create_event(title="", start="2026-05-08T10:00:00", end="2026-05-08T11:00:00")
    assert exc_info.value.code == "invalid_request"


def test_find_free_slot_found(mock_calendar: MockCalendar) -> None:
    result = mock_calendar.find_free_slot(
        duration_minutes=60,
        time_min="2026-05-08T09:00:00",
        time_max="2026-05-08T18:00:00",
    )
    assert result["ok"] is True
    assert result["found"] is True
    assert "start" in result
    assert "end" in result


def test_find_free_slot_2_hours(mock_calendar: MockCalendar) -> None:
    result = mock_calendar.find_free_slot(
        duration_minutes=120,
        time_min="2026-05-08T09:00:00",
        time_max="2026-05-08T18:00:00",
    )
    assert result["ok"] is True
    assert result["found"] is True


def test_find_free_slot_invalid_duration(mock_calendar: MockCalendar) -> None:
    with pytest.raises(MockError) as exc_info:
        mock_calendar.find_free_slot(
            duration_minutes=0,
            time_min="2026-05-08T09:00:00",
            time_max="2026-05-08T18:00:00",
        )
    assert exc_info.value.code == "invalid_request"
