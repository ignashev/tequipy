"""Google Calendar tool definitions and handlers."""

from __future__ import annotations

from typing import Any

from src.mocks.calendar_mock import MockCalendar
from src.tools.registry import ToolRegistry
from src.types import ToolDefinition


def register_calendar_tools(registry: ToolRegistry, calendar: MockCalendar) -> None:
    """Register all Calendar tools into the registry."""

    # list_events
    async def list_events(args: dict[str, Any]) -> Any:
        return calendar.list_events(
            time_min=args.get("time_min"),
            time_max=args.get("time_max"),
        )

    registry.register(
        "calendar_list_events",
        ToolDefinition(
            name="calendar_list_events",
            description="List calendar events, optionally filtered by time range.",
            input_schema={
                "type": "object",
                "properties": {
                    "time_min": {
                        "type": "string",
                        "description": "Start of time range in YYYY-MM-DDTHH:MM:SS format",
                    },
                    "time_max": {
                        "type": "string",
                        "description": "End of time range in YYYY-MM-DDTHH:MM:SS format",
                    },
                },
            },
        ),
        list_events,
    )

    # create_event
    async def create_event(args: dict[str, Any]) -> Any:
        return calendar.create_event(
            title=args["title"],
            start=args["start"],
            end=args["end"],
            attendees=args.get("attendees"),
            description=args.get("description", ""),
        )

    registry.register(
        "calendar_create_event",
        ToolDefinition(
            name="calendar_create_event",
            description="Create a new calendar event.",
            input_schema={
                "type": "object",
                "properties": {
                    "title": {"type": "string", "description": "Event title"},
                    "start": {
                        "type": "string",
                        "description": "Start time in YYYY-MM-DDTHH:MM:SS format",
                    },
                    "end": {
                        "type": "string",
                        "description": "End time in YYYY-MM-DDTHH:MM:SS format",
                    },
                    "attendees": {
                        "type": "array",
                        "items": {"type": "string"},
                        "description": "List of attendee email addresses",
                    },
                    "description": {
                        "type": "string",
                        "description": "Event description or notes",
                    },
                },
                "required": ["title", "start", "end"],
            },
        ),
        create_event,
    )

    # find_free_slot
    async def find_free_slot(args: dict[str, Any]) -> Any:
        return calendar.find_free_slot(
            duration_minutes=args["duration_minutes"],
            time_min=args["time_min"],
            time_max=args["time_max"],
            working_hours_start=args.get("working_hours_start", 9),
            working_hours_end=args.get("working_hours_end", 18),
        )

    registry.register(
        "calendar_find_free_slot",
        ToolDefinition(
            name="calendar_find_free_slot",
            description=(
                "Find the first free time slot of a given duration within a time range, "
                "respecting working hours."
            ),
            input_schema={
                "type": "object",
                "properties": {
                    "duration_minutes": {
                        "type": "integer",
                        "description": "Required slot duration in minutes",
                    },
                    "time_min": {
                        "type": "string",
                        "description": "Start of search range in YYYY-MM-DDTHH:MM:SS format",
                    },
                    "time_max": {
                        "type": "string",
                        "description": "End of search range in YYYY-MM-DDTHH:MM:SS format",
                    },
                    "working_hours_start": {
                        "type": "integer",
                        "description": "Working day start hour (default 9)",
                    },
                    "working_hours_end": {
                        "type": "integer",
                        "description": "Working day end hour (default 18)",
                    },
                },
                "required": ["duration_minutes", "time_min", "time_max"],
            },
        ),
        find_free_slot,
    )
