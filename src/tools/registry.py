"""Tool registry: register tools and dispatch calls."""

from __future__ import annotations

import asyncio
import json
import logging
from typing import Any, Callable, Awaitable

from src.types import ToolDefinition, ToolCall, ToolResult

logger = logging.getLogger(__name__)

Handler = Callable[[dict[str, Any]], Awaitable[Any]]


class ToolRegistry:
    """Manages tool definitions and dispatches tool calls."""

    def __init__(self) -> None:
        self._definitions: dict[str, ToolDefinition] = {}
        self._handlers: dict[str, Handler] = {}

    def register(
        self,
        name: str,
        definition: ToolDefinition,
        handler: Handler,
    ) -> None:
        """Register a tool with its definition and async handler."""
        self._definitions[name] = definition
        self._handlers[name] = handler
        logger.debug(f"Registered tool: {name}")

    def get_definitions(self) -> list[ToolDefinition]:
        """Return all registered tool definitions."""
        return list(self._definitions.values())

    async def execute(self, tool_call: ToolCall) -> ToolResult:
        """Execute a single tool call, catching errors."""
        handler = self._handlers.get(tool_call.name)
        if handler is None:
            return ToolResult(
                tool_use_id=tool_call.id,
                content=f"Unknown tool: {tool_call.name}",
                is_error=True,
            )
        logger.info(f"[Tool] {tool_call.name} called with: {json.dumps(tool_call.input)}")
        try:
            result = await handler(tool_call.input)
            content = json.dumps(result, indent=2) if isinstance(result, dict) else str(result)
            logger.info(f"[Tool] {tool_call.name} succeeded")
            return ToolResult(tool_use_id=tool_call.id, content=content)
        except Exception as exc:
            logger.warning(f"[Tool] {tool_call.name} failed: {exc}")
            return ToolResult(
                tool_use_id=tool_call.id,
                content=str(exc),
                is_error=True,
            )

    async def execute_all(self, tool_calls: list[ToolCall]) -> list[ToolResult]:
        """Execute multiple tool calls concurrently."""
        return list(await asyncio.gather(*[self.execute(tc) for tc in tool_calls]))
