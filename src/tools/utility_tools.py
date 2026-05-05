"""Utility tool definitions (no mock backend)."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from src.tools.registry import ToolRegistry
from src.types import ToolDefinition


def register_utility_tools(registry: ToolRegistry) -> None:
    """Register utility/system tools into the registry."""

    async def get_current_date(args: dict[str, Any]) -> Any:
        now = datetime.now()
        return {
            "date": now.strftime("%Y-%m-%d"),
            "time": now.strftime("%H:%M:%S"),
            "datetime": now.strftime("%Y-%m-%dT%H:%M:%S"),
            "weekday": now.strftime("%A"),
        }

    registry.register(
        "get_current_date",
        ToolDefinition(
            name="get_current_date",
            description="Get the current local date and time.",
            input_schema={"type": "object", "properties": {}},
        ),
        get_current_date,
    )
