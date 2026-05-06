"""Unit tests for MockCalendar."""

from __future__ import annotations

import pytest

from src.mocks.base import MockError
from src.mocks.calendar_mock import MockCalendar
from src.tools.registry import ToolRegistry
from src.types import ToolCall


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


def test_find_free_slot_invalid_time_format(mock_calendar: MockCalendar) -> None:
    """find_free_slot raises on invalid time_min / time_max format (lines 107-108)."""
    with pytest.raises(MockError) as exc_info:
        mock_calendar.find_free_slot(
            duration_minutes=60,
            time_min="not-a-date",
            time_max="2026-05-08T18:00:00",
        )
    assert exc_info.value.code == "invalid_time_format"


def test_find_free_slot_advances_before_working_hours(mock_calendar: MockCalendar) -> None:
    """Cursor advances to working_hours_start when time_min is before 9 am (line 124)."""
    result = mock_calendar.find_free_slot(
        duration_minutes=30,
        time_min="2026-05-08T06:00:00",
        time_max="2026-05-08T18:00:00",
    )
    assert result["ok"] is True
    assert result["found"] is True
    assert result["start"] >= "2026-05-08T09:00:00"


def test_find_free_slot_slot_crosses_end_of_day(mock_calendar: MockCalendar) -> None:
    """Slot that would cross EOD is skipped; found on the next morning (lines 138-141)."""
    result = mock_calendar.find_free_slot(
        duration_minutes=60,
        time_min="2026-05-08T17:30:00",
        time_max="2026-05-09T18:00:00",
    )
    assert result["ok"] is True
    assert result["found"] is True
    assert result["start"].startswith("2026-05-09")


def test_find_free_slot_skips_busy_event(mock_calendar: MockCalendar) -> None:
    """Cursor jumps past a conflicting busy event (lines 147-149)."""
    mock_calendar.create_event(
        title="Blocker",
        start="2026-05-08T09:00:00",
        end="2026-05-08T11:00:00",
    )
    result = mock_calendar.find_free_slot(
        duration_minutes=30,
        time_min="2026-05-08T09:00:00",
        time_max="2026-05-08T18:00:00",
    )
    assert result["ok"] is True
    assert result["found"] is True
    assert result["start"] >= "2026-05-08T11:00:00"


def test_find_free_slot_cursor_lands_at_eod(mock_calendar: MockCalendar) -> None:
    """Busy event ending past working_hours_end (18:00) triggers cursor >= eod branch (lines 128-132)."""
    # Block the entire day so the cursor reaches the late event
    mock_calendar.create_event(
        title="All morning",
        start="2026-05-08T09:00:00",
        end="2026-05-08T17:00:00",
    )
    # This event ends at 18:30 — cursor jumps to 18:30 which is >= working_hours_end
    mock_calendar.create_event(
        title="Late blocker",
        start="2026-05-08T17:00:00",
        end="2026-05-08T18:30:00",
    )
    result = mock_calendar.find_free_slot(
        duration_minutes=30,
        time_min="2026-05-08T09:00:00",
        time_max="2026-05-09T18:00:00",
    )
    assert result["ok"] is True
    assert result["found"] is True
    assert result["start"].startswith("2026-05-09")


def test_find_free_slot_no_slot_found(mock_calendar: MockCalendar) -> None:
    """Returns found=False when the entire range is blocked (line 159)."""
    mock_calendar.create_event(
        title="Full-day block",
        start="2026-05-08T09:00:00",
        end="2026-05-08T18:00:00",
    )
    result = mock_calendar.find_free_slot(
        duration_minutes=60,
        time_min="2026-05-08T09:00:00",
        time_max="2026-05-08T18:00:00",
    )
    assert result["ok"] is True
    assert result["found"] is False
    assert "message" in result


# ------------------------------------------------------------------ #
# Via-registry tests (exercise tool handler bodies)                   #
# ------------------------------------------------------------------ #

@pytest.mark.asyncio
async def test_calendar_create_event_via_registry(registry: ToolRegistry) -> None:
    call = ToolCall(
        id="tc_cal",
        name="calendar_create_event",
        input={
            "title": "Team Sync",
            "start": "2026-05-10T10:00:00",
            "end": "2026-05-10T11:00:00",
            "attendees": ["alice@example.com"],
        },
    )
    result = await registry.execute(call)
    assert not result.is_error
    assert "Team Sync" in result.content
