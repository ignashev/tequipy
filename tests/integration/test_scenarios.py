"""Integration tests for all 4 demo scenarios."""

from __future__ import annotations

from typing import Any

import pytest

from tests.conftest import (
    MockLLMClient,
    make_text_response,
    make_tool_response,
    make_multi_tool_response,
)
from src.agent.loop import AgentLoop
from src.mocks.calendar_mock import MockCalendar
from src.mocks.slack_mock import MockSlack
from src.mocks.jira_mock import MockJira


# ------------------------------------------------------------------ #
# Scenario A — Simple action: send Slack message                      #
# ------------------------------------------------------------------ #

@pytest.mark.asyncio
async def test_scenario_a_send_slack_message(
    registry: Any,
    mock_slack: MockSlack,
) -> None:
    """Scenario A: Send 'Deployment of v2.4.1 completed successfully.' to #engineering."""
    responses = [
        make_tool_response(
            "tu1",
            "slack_send_message",
            {
                "channel": "#engineering",
                "text": "Deployment of v2.4.1 completed successfully.",
            },
        ),
        make_text_response(
            "Done! I sent 'Deployment of v2.4.1 completed successfully.' to #engineering."
        ),
    ]
    llm = MockLLMClient(responses)
    agent = AgentLoop(llm=llm, registry=registry, max_steps=10)  # type: ignore[arg-type]

    result = await agent.run(
        "Send a message to #engineering: Deployment of v2.4.1 completed successfully."
    )

    # Exact message landed in the mock
    msgs = mock_slack.search_messages("v2.4.1")["messages"]
    assert len(msgs) == 1
    assert msgs[0]["channel_name"] == "engineering"
    assert msgs[0]["text"] == "Deployment of v2.4.1 completed successfully."
    # Result text confirms action
    assert "v2.4.1" in result or "engineering" in result.lower()


# ------------------------------------------------------------------ #
# Scenario B — Multi-step: create Jira, assign, notify Slack          #
# ------------------------------------------------------------------ #

@pytest.mark.asyncio
async def test_scenario_b_multi_step(
    registry: Any,
    mock_jira: MockJira,
    mock_slack: MockSlack,
) -> None:
    """Scenario B: Create Jira ticket for login bug, assign, notify #backend-team."""
    responses = [
        # Step 1: create Jira issue
        make_tool_response(
            "tu1",
            "jira_create_issue",
            {"title": "Fix login bug", "description": "Users cannot log in"},
        ),
        # Step 2: assign issue + send Slack message (concurrent)
        make_multi_tool_response([
            ("tu2", "jira_assign_issue", {"issue_id": "PROJ-3", "assignee": "alice"}),
            ("tu3", "slack_send_message", {"channel": "#backend-team", "text": "Jira ticket PROJ-3 created for login bug."}),
        ]),
        # Final answer
        make_text_response("Created PROJ-3, assigned to alice, notified #backend-team."),
    ]
    llm = MockLLMClient(responses)
    agent = AgentLoop(llm=llm, registry=registry, max_steps=10)  # type: ignore[arg-type]

    result = await agent.run(
        "Create a Jira ticket for the login bug, assign it to alice, then notify #backend-team on Slack."
    )

    # Issue created
    issues = mock_jira.list_issues()["issues"]
    login_issue = next((i for i in issues if i["title"] == "Fix login bug"), None)
    assert login_issue is not None, "Jira issue not created"

    # Issue assigned to alice (verify via get_issue for fresh data)
    fetched = mock_jira.get_issue("PROJ-3")["issue"]
    assert fetched["assignee"] == "alice"

    # Slack message mentions the ticket ID
    slack_msgs = mock_slack.search_messages("login")["messages"]
    assert any(
        "PROJ-3" in m["text"] or "login" in m["text"].lower() for m in slack_msgs
    ), "Slack notification not sent"

    # Final result text acknowledges multi-step completion
    assert any(kw in result.lower() for kw in ("proj-3", "login", "alice", "backend"))


# ------------------------------------------------------------------ #
# Scenario C — Search and aggregation: calendar events + free slot    #
# ------------------------------------------------------------------ #

@pytest.mark.asyncio
async def test_scenario_c_calendar(registry: Any, mock_calendar: MockCalendar) -> None:
    """Scenario C: List this week's events and find a free 2-hour slot."""
    responses = [
        # Step 1: list events
        make_tool_response(
            "tu1",
            "calendar_list_events",
            {
                "time_min": "2026-05-04T00:00:00",
                "time_max": "2026-05-10T23:59:59",
            },
        ),
        # Step 2: find free slot
        make_tool_response(
            "tu2",
            "calendar_find_free_slot",
            {
                "duration_minutes": 120,
                "time_min": "2026-05-04T09:00:00",
                "time_max": "2026-05-10T18:00:00",
            },
        ),
        # Final answer
        make_text_response(
            "You have 3 events this week. Next free 2-hour slot: 2026-05-05T10:00:00 to 2026-05-05T12:00:00."
        ),
    ]
    llm = MockLLMClient(responses)
    agent = AgentLoop(llm=llm, registry=registry, max_steps=10)  # type: ignore[arg-type]

    result = await agent.run(
        "Show me all my calendar events this week and find a free 2-hour slot for a meeting."
    )

    # Calendar mock has events for the week
    events_response = mock_calendar.list_events(
        time_min="2026-05-04T00:00:00",
        time_max="2026-05-10T23:59:59",
    )
    assert events_response["ok"] is True

    # find_free_slot tool is functional and returns a valid free slot
    slot = mock_calendar.find_free_slot(
        duration_minutes=120,
        time_min="2026-05-04T09:00:00",
        time_max="2026-05-10T18:00:00",
    )
    assert slot["ok"] is True
    assert slot["found"] is True  # at least one free 2h slot exists in the week

    # Result text is meaningful and reflects calendar data
    assert len(result) > 10
    assert any(kw in result.lower() for kw in ("free", "slot", "2026", "event", "hour", "meeting"))


# ------------------------------------------------------------------ #
# Scenario D — Ambiguous prompt: agent asks for clarification         #
# ------------------------------------------------------------------ #

@pytest.mark.asyncio
async def test_scenario_d_ambiguous_prompt(
    registry: Any,
    mock_slack: MockSlack,
    mock_jira: MockJira,
) -> None:
    """Scenario D: Ambiguous 'Send an update.' triggers clarification question."""
    clarification = "Could you please clarify: where should the update be sent (Slack channel, email)? What should the message say?"
    responses = [make_text_response(clarification)]
    llm = MockLLMClient(responses)
    agent = AgentLoop(llm=llm, registry=registry, max_steps=10)  # type: ignore[arg-type]

    # Snapshot state before
    slack_before = len(mock_slack._store.get("messages", []))
    jira_before = mock_jira.list_issues()["total"]

    result = await agent.run("Send an update.")

    # No tools were invoked — mocks unchanged
    assert len(mock_slack._store.get("messages", [])) == slack_before
    assert mock_jira.list_issues()["total"] == jira_before

    # Agent asked for clarification
    assert len(result) > 0
    assert any(kw in result.lower() for kw in ("?", "clarif", "where", "what", "which", "channel"))
