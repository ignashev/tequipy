"""Jira tool definitions and handlers."""

from __future__ import annotations

from typing import Any

from src.mocks.base import JiraService
from src.tools.registry import ToolRegistry
from src.types import ToolDefinition


def register_jira_tools(registry: ToolRegistry, jira: JiraService) -> None:
    """Register all Jira tools into the registry."""

    # create_issue
    async def create_issue(args: dict[str, Any]) -> Any:
        return jira.create_issue(
            title=args["title"],
            description=args.get("description", ""),
            assignee=args.get("assignee"),
            priority=args.get("priority", "Medium"),
            labels=args.get("labels"),
        )

    registry.register(
        "jira_create_issue",
        ToolDefinition(
            name="jira_create_issue",
            description="Create a new Jira issue/ticket.",
            input_schema={
                "type": "object",
                "properties": {
                    "title": {"type": "string", "description": "Issue title/summary"},
                    "description": {"type": "string", "description": "Detailed issue description"},
                    "assignee": {"type": "string", "description": "Username to assign the issue to"},
                    "priority": {
                        "type": "string",
                        "enum": ["Low", "Medium", "High", "Critical"],
                        "description": "Issue priority (default: Medium)",
                    },
                    "labels": {
                        "type": "array",
                        "items": {"type": "string"},
                        "description": "Labels to tag the issue with",
                    },
                },
                "required": ["title"],
            },
        ),
        create_issue,
    )

    # get_issue
    async def get_issue(args: dict[str, Any]) -> Any:
        return jira.get_issue(issue_id=args["issue_id"])

    registry.register(
        "jira_get_issue",
        ToolDefinition(
            name="jira_get_issue",
            description="Get details of a specific Jira issue by ID.",
            input_schema={
                "type": "object",
                "properties": {
                    "issue_id": {"type": "string", "description": "Issue ID (e.g. 'PROJ-1')"},
                },
                "required": ["issue_id"],
            },
        ),
        get_issue,
    )

    # assign_issue
    async def assign_issue(args: dict[str, Any]) -> Any:
        return jira.assign_issue(issue_id=args["issue_id"], assignee=args["assignee"])

    registry.register(
        "jira_assign_issue",
        ToolDefinition(
            name="jira_assign_issue",
            description="Assign a Jira issue to a user.",
            input_schema={
                "type": "object",
                "properties": {
                    "issue_id": {"type": "string", "description": "Issue ID to assign"},
                    "assignee": {"type": "string", "description": "Username to assign the issue to"},
                },
                "required": ["issue_id", "assignee"],
            },
        ),
        assign_issue,
    )

    # update_status
    async def update_status(args: dict[str, Any]) -> Any:
        return jira.update_status(issue_id=args["issue_id"], status=args["status"])

    registry.register(
        "jira_update_status",
        ToolDefinition(
            name="jira_update_status",
            description="Transition a Jira issue to a new status.",
            input_schema={
                "type": "object",
                "properties": {
                    "issue_id": {"type": "string", "description": "Issue ID to update"},
                    "status": {
                        "type": "string",
                        "enum": ["Open", "In Progress", "In Review", "Done", "Closed"],
                        "description": "New status for the issue",
                    },
                },
                "required": ["issue_id", "status"],
            },
        ),
        update_status,
    )

    # list_issues
    async def list_issues(args: dict[str, Any]) -> Any:
        return jira.list_issues(
            assignee=args.get("assignee"),
            status=args.get("status"),
            project_key=args.get("project_key"),
        )

    registry.register(
        "jira_list_issues",
        ToolDefinition(
            name="jira_list_issues",
            description="List Jira issues with optional filters.",
            input_schema={
                "type": "object",
                "properties": {
                    "assignee": {"type": "string", "description": "Filter by assignee username"},
                    "status": {
                        "type": "string",
                        "description": "Filter by status",
                    },
                    "project_key": {
                        "type": "string",
                        "description": "Filter by project key (e.g. 'PROJ')",
                    },
                },
            },
        ),
        list_issues,
    )
