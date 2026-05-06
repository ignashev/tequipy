"""Figma tool definitions and handlers."""

from __future__ import annotations

from typing import Any

from src.mocks.base import FigmaService
from src.tools.registry import ToolRegistry
from src.types import ToolDefinition


def register_figma_tools(registry: ToolRegistry, figma: FigmaService) -> None:
    """Register all Figma tools into the registry."""

    # get_file_info
    async def get_file_info(args: dict[str, Any]) -> Any:
        return figma.get_file_info(file_id=args["file_id"])

    registry.register(
        "figma_get_file_info",
        ToolDefinition(
            name="figma_get_file_info",
            description="Get metadata for a Figma file (name, version, last modified).",
            input_schema={
                "type": "object",
                "properties": {
                    "file_id": {"type": "string", "description": "Figma file ID"},
                },
                "required": ["file_id"],
            },
        ),
        get_file_info,
    )

    # add_comment
    async def add_comment(args: dict[str, Any]) -> Any:
        return figma.add_comment(
            file_id=args["file_id"],
            message=args["message"],
            user=args.get("user", "bot"),
        )

    registry.register(
        "figma_add_comment",
        ToolDefinition(
            name="figma_add_comment",
            description="Add a comment to a Figma file.",
            input_schema={
                "type": "object",
                "properties": {
                    "file_id": {"type": "string", "description": "Figma file ID"},
                    "message": {"type": "string", "description": "Comment text"},
                    "user": {
                        "type": "string",
                        "description": "Commenter username (default: bot)",
                    },
                },
                "required": ["file_id", "message"],
            },
        ),
        add_comment,
    )

    # list_comments
    async def list_comments(args: dict[str, Any]) -> Any:
        return figma.list_comments(file_id=args["file_id"])

    registry.register(
        "figma_list_comments",
        ToolDefinition(
            name="figma_list_comments",
            description="List all comments on a Figma file.",
            input_schema={
                "type": "object",
                "properties": {
                    "file_id": {"type": "string", "description": "Figma file ID"},
                },
                "required": ["file_id"],
            },
        ),
        list_comments,
    )
