"""Gmail tool definitions and handlers."""

from __future__ import annotations

from typing import Any

from src.mocks.base import GmailService
from src.tools.registry import ToolRegistry
from src.types import ToolDefinition


def register_gmail_tools(registry: ToolRegistry, gmail: GmailService) -> None:
    """Register all Gmail tools into the registry."""

    # send_email
    async def send_email(args: dict[str, Any]) -> Any:
        to = args["to"]
        if isinstance(to, str):
            to = [to]
        return gmail.send_email(
            to=to,
            subject=args["subject"],
            body=args["body"],
            sender=args.get("sender", "bot@example.com"),
        )

    registry.register(
        "gmail_send_email",
        ToolDefinition(
            name="gmail_send_email",
            description="Send an email via Gmail.",
            input_schema={
                "type": "object",
                "properties": {
                    "to": {
                        "oneOf": [
                            {"type": "string"},
                            {"type": "array", "items": {"type": "string"}},
                        ],
                        "description": "Recipient email address(es)",
                    },
                    "subject": {"type": "string", "description": "Email subject"},
                    "body": {"type": "string", "description": "Email body text"},
                    "sender": {
                        "type": "string",
                        "description": "Sender email (default: bot@example.com)",
                    },
                },
                "required": ["to", "subject", "body"],
            },
        ),
        send_email,
    )

    # list_inbox
    async def list_inbox(args: dict[str, Any]) -> Any:
        return gmail.list_inbox(
            max_results=args.get("max_results", 20),
            label=args.get("label", "inbox"),
        )

    registry.register(
        "gmail_list_inbox",
        ToolDefinition(
            name="gmail_list_inbox",
            description="List emails in the Gmail inbox.",
            input_schema={
                "type": "object",
                "properties": {
                    "max_results": {
                        "type": "integer",
                        "description": "Maximum number of emails to return (default: 20)",
                    },
                    "label": {
                        "type": "string",
                        "description": "Label to filter by (default: 'inbox')",
                    },
                },
            },
        ),
        list_inbox,
    )

    # search_threads
    async def search_threads(args: dict[str, Any]) -> Any:
        return gmail.search_threads(query=args["query"])

    registry.register(
        "gmail_search_threads",
        ToolDefinition(
            name="gmail_search_threads",
            description="Search Gmail threads by keyword in subject or body.",
            input_schema={
                "type": "object",
                "properties": {
                    "query": {
                        "type": "string",
                        "description": "Search query to find emails",
                    }
                },
                "required": ["query"],
            },
        ),
        search_threads,
    )

    # get_thread
    async def get_thread(args: dict[str, Any]) -> Any:
        return gmail.get_thread(thread_id=args["thread_id"])

    registry.register(
        "gmail_get_thread",
        ToolDefinition(
            name="gmail_get_thread",
            description="Get all messages in a Gmail thread by thread ID.",
            input_schema={
                "type": "object",
                "properties": {
                    "thread_id": {
                        "type": "string",
                        "description": "Thread ID to retrieve",
                    }
                },
                "required": ["thread_id"],
            },
        ),
        get_thread,
    )
