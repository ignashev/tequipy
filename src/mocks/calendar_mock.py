"""Mock Google Calendar API backend."""

from __future__ import annotations

import copy
import shutil
import uuid
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

from src.mocks.base import JSONStore, MockError, check_error_injection


_DT_FMT = "%Y-%m-%dT%H:%M:%S"


def _parse_dt(s: str) -> datetime:
    return datetime.strptime(s, _DT_FMT)


class MockCalendar:
    """Simulates Google Calendar API with JSON persistence."""

    def __init__(self, data_dir: str) -> None:
        seed = Path(__file__).parent.parent.parent / "data" / "seed_calendar.json"
        store_path = Path(data_dir) / "calendar.json"
        if not store_path.exists():
            store_path.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(seed, store_path)
        self._store = JSONStore(str(store_path))

    # ------------------------------------------------------------------ #
    # Public API                                                           #
    # ------------------------------------------------------------------ #

    def list_events(
        self, time_min: str | None = None, time_max: str | None = None
    ) -> dict[str, Any]:
        """List events, optionally filtered by time range."""
        check_error_injection()
        events: list[dict[str, Any]] = copy.deepcopy(self._store.get("events", []))

        if time_min:
            tmin = _parse_dt(time_min)
            events = [e for e in events if _parse_dt(e["start"]) >= tmin]
        if time_max:
            tmax = _parse_dt(time_max)
            events = [e for e in events if _parse_dt(e["start"]) <= tmax]

        events.sort(key=lambda e: e["start"])
        return {"ok": True, "events": events, "count": len(events)}

    def create_event(
        self,
        title: str,
        start: str,
        end: str,
        attendees: list[str] | None = None,
        description: str = "",
    ) -> dict[str, Any]:
        """Create a new calendar event."""
        check_error_injection()
        if not title or not title.strip():
            raise MockError("invalid_request", "Event title cannot be empty.")
        try:
            start_dt = _parse_dt(start)
            end_dt = _parse_dt(end)
        except ValueError as exc:
            raise MockError(
                "invalid_time_format",
                f"Time must be in format YYYY-MM-DDTHH:MM:SS. Got: {exc}",
            ) from exc
        if end_dt <= start_dt:
            raise MockError("invalid_request", "Event end time must be after start time.")

        next_id = self._store.get("next_id", 1)
        event: dict[str, Any] = {
            "id": f"EVT{next_id:03d}",
            "title": title,
            "start": start,
            "end": end,
            "attendees": attendees or [],
            "description": description,
        }
        events: list[dict[str, Any]] = copy.deepcopy(self._store.get("events", []))
        events.append(event)
        self._store.set("events", events)
        self._store.set("next_id", next_id + 1)
        return {"ok": True, "event": event}

    def find_free_slot(
        self,
        duration_minutes: int,
        time_min: str,
        time_max: str,
        working_hours_start: int = 9,
        working_hours_end: int = 18,
    ) -> dict[str, Any]:
        """Find the first free slot of given duration in the time range."""
        check_error_injection()
        if duration_minutes <= 0:
            raise MockError("invalid_request", "Duration must be positive.")
        try:
            range_start = _parse_dt(time_min)
            range_end = _parse_dt(time_max)
        except ValueError as exc:
            raise MockError("invalid_time_format", str(exc)) from exc

        events: list[dict[str, Any]] = self._store.get("events", [])
        busy: list[tuple[datetime, datetime]] = []
        for e in events:
            s = _parse_dt(e["start"])
            en = _parse_dt(e["end"])
            if s < range_end and en > range_start:
                busy.append((s, en))
        busy.sort(key=lambda x: x[0])

        duration = timedelta(minutes=duration_minutes)
        cursor = range_start

        # Advance to working hours start
        if cursor.hour < working_hours_start:
            cursor = cursor.replace(hour=working_hours_start, minute=0, second=0)

        while cursor + duration <= range_end:
            # Skip past end of day
            if cursor.hour >= working_hours_end:
                cursor = (cursor + timedelta(days=1)).replace(
                    hour=working_hours_start, minute=0, second=0
                )
                continue

            slot_end = cursor + duration
            # Clamp to working hours
            eod = cursor.replace(hour=working_hours_end, minute=0, second=0)
            if slot_end > eod:
                cursor = (cursor + timedelta(days=1)).replace(
                    hour=working_hours_start, minute=0, second=0
                )
                continue

            # Check against busy times
            conflict = False
            for bstart, bend in busy:
                if cursor < bend and slot_end > bstart:
                    cursor = bend
                    conflict = True
                    break
            if not conflict:
                return {
                    "ok": True,
                    "found": True,
                    "start": cursor.strftime(_DT_FMT),
                    "end": slot_end.strftime(_DT_FMT),
                    "duration_minutes": duration_minutes,
                }

        return {"ok": True, "found": False, "message": "No free slot found in the given range."}
