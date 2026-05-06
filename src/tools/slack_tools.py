"""Slack tool definitions and handlers."""

from __future__ import annotations

import json
from typing import Any

from src.mocks.base import SlackService
from src.tools.registry import ToolRegistry
from src.types import ToolDefinition


def register_slack_tools(registry: ToolRegistry, slack: SlackService) -> None:
    """Register all Slack tools into the registry."""

    # send_message
    async def send_message(args: dict[str, Any]) -> Any:
        return slack.send_message(
            channel=args["channel"],
            text=args["text"],
            user=args.get("user", "bot"),
        )

    registry.register(
        "slack_send_message",
        ToolDefinition(
            name="slack_send_message",
            description="Send a message to a Slack channel.",
            input_schema={
                "type": "object",
                "properties": {
                    "channel": {
                        "type": "string",
                        "description": "Channel name (e.g. '#general' or 'general')",
                    },
                    "text": {
                        "type": "string",
                        "description": "Message text to send",
                    },
                    "user": {
                        "type": "string",
                        "description": "Sender username (default: 'bot')",
                    },
                },
                "required": ["channel", "text"],
            },
        ),
        send_message,
    )

    # list_channels
    async def list_channels(args: dict[str, Any]) -> Any:
        return slack.list_channels()

    registry.register(
        "slack_list_channels",
        ToolDefinition(
            name="slack_list_channels",
            description="List all available Slack channels.",
            input_schema={"type": "object", "properties": {}},
        ),
        list_channels,
    )

    # search_messages
    async def search_messages(args: dict[str, Any]) -> Any:
        return slack.search_messages(query=args["query"])

    registry.register(
        "slack_search_messages",
        ToolDefinition(
            name="slack_search_messages",
            description="Search Slack messages by keyword.",
            input_schema={
                "type": "object",
                "properties": {
                    "query": {
                        "type": "string",
                        "description": "Search query to find messages",
                    }
                },
                "required": ["query"],
            },
        ),
        search_messages,
    )

    # get_user
    async def get_user(args: dict[str, Any]) -> Any:
        return slack.get_user(username=args["username"])

    registry.register(
        "slack_get_user",
        ToolDefinition(
            name="slack_get_user",
            description="Get Slack user info by username.",
            input_schema={
                "type": "object",
                "properties": {
                    "username": {
                        "type": "string",
                        "description": "Slack username to look up",
                    }
                },
                "required": ["username"],
            },
        ),
        get_user,
    )
