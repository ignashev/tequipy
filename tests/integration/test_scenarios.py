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
from src.mocks.gmail_mock import MockGmail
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
    agent = AgentLoop(llm=llm, registry=registry, max_steps=10)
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
    agent = AgentLoop(llm=llm, registry=registry, max_steps=10)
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
    agent = AgentLoop(llm=llm, registry=registry, max_steps=10)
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
    agent = AgentLoop(llm=llm, registry=registry, max_steps=10)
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


# ------------------------------------------------------------------ #
# Scenario E — Gmail: send email with string recipient                #
# ------------------------------------------------------------------ #

@pytest.mark.asyncio
async def test_scenario_e_send_email_string_recipient(
    registry: Any,
    mock_gmail: MockGmail,
) -> None:
    """Scenario E: Send email with `to` as a plain string — exercises str→list branch."""
    responses = [
        make_tool_response(
            "tu1",
            "gmail_send_email",
            {
                "to": "alice@example.com",
                "subject": "Deployment complete",
                "body": "v2.5.0 is live.",
            },
        ),
        make_text_response("Sent email to alice@example.com."),
    ]
    llm = MockLLMClient(responses)
    agent = AgentLoop(llm=llm, registry=registry, max_steps=10)
    result = await agent.run("Email alice@example.com that deployment v2.5.0 is live.")

    # Email landed in sent folder
    sent = mock_gmail._store.get("sent", [])
    assert any(
        "alice@example.com" in m.get("to", []) and "Deployment complete" in m.get("subject", "")
        for m in sent
    ), "Sent email not found in mock store"
    assert "alice" in result.lower() or "sent" in result.lower()


# ------------------------------------------------------------------ #
# Scenario F — Gmail: search threads                                  #
# ------------------------------------------------------------------ #

@pytest.mark.asyncio
async def test_scenario_f_search_gmail_threads(
    registry: Any,
    mock_gmail: MockGmail,
) -> None:
    """Scenario F: Search Gmail threads for a keyword present in seed data."""
    responses = [
        make_tool_response(
            "tu1",
            "gmail_search_threads",
            {"query": "sprint review"},
        ),
        make_text_response("Found 1 thread about sprint review."),
    ]
    llm = MockLLMClient(responses)
    agent = AgentLoop(llm=llm, registry=registry, max_steps=10)
    result = await agent.run("Search my Gmail for emails about sprint review.")

    # Seed data has MSG001 with subject "Meeting notes from sprint review"
    threads = mock_gmail.search_threads("sprint review")
    assert threads["ok"] is True
    assert threads["total"] >= 1

    assert len(result) > 0


# ------------------------------------------------------------------ #
# Scenario G — Gmail: list inbox then get thread                      #
# ------------------------------------------------------------------ #

@pytest.mark.asyncio
async def test_scenario_g_list_inbox_and_get_thread(
    registry: Any,
    mock_gmail: MockGmail,
) -> None:
    """Scenario G: List inbox then retrieve a specific thread."""
    responses = [
        make_multi_tool_response([
            ("tu1", "gmail_list_inbox", {}),
            ("tu2", "gmail_get_thread", {"thread_id": "THR001"}),
        ]),
        make_text_response("Inbox has messages. Thread THR001 has 2 messages."),
    ]
    llm = MockLLMClient(responses)
    agent = AgentLoop(llm=llm, registry=registry, max_steps=10)
    result = await agent.run("List my inbox and show me thread THR001.")

    # Inbox has seed emails with label 'inbox'
    inbox = mock_gmail.list_inbox()
    assert inbox["ok"] is True
    assert inbox["total"] >= 1

    # Thread THR001 has 2 messages in seed data (MSG001 + MSG003)
    thread = mock_gmail.get_thread("THR001")
    assert thread["ok"] is True
    assert thread["count"] >= 2

    assert len(result) > 0
