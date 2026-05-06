"""ReAct agent loop — orchestrates LLM calls and tool execution."""

from __future__ import annotations

import logging
from typing import Any

from src.tools.registry import ToolRegistry
from src.types import AgentContext, ToolCall, ToolResult, LLMResponse

logger = logging.getLogger(__name__)

SYSTEM_PROMPT = """You are a helpful workplace AI assistant. You have access to tools for:
- Slack: send messages, list channels, search messages
- Google Calendar: list events, create events, find free time slots
- Jira: create issues, get issues, assign issues, update status, list issues
- Gmail: send emails, list inbox, search threads, get thread details
- Figma: get file info, add comments, list comments
- Utility: get current date and time

When the user asks you to do something:
1. Use the appropriate tools to accomplish the task
2. You can call multiple tools if needed
3. Report what actions you took and their results
4. If the request is ambiguous, ask for clarification instead of guessing

Always confirm what was done after completing actions."""


class AgentLoop:
    """Implements the ReAct (Reason + Act) loop."""

    def __init__(
        self,
        llm: Any,
        registry: ToolRegistry,
        max_steps: int = 10,
    ) -> None:
        self._llm = llm
        self._registry = registry
        self._max_steps = max_steps

    async def run(self, user_prompt: str, context: AgentContext | None = None) -> str:
        """Process a user prompt and return the agent's final response.

        Args:
            user_prompt: The user's natural language request.
            context: Optional existing conversation context. Creates fresh context if None.

        Returns:
            The agent's final text response.
        """
        if context is None:
            context = AgentContext(system_prompt=SYSTEM_PROMPT)

        context.add_user_message(user_prompt)
        tools = self._registry.get_definitions()
        executed_tools: list[str] = []

        for step in range(self._max_steps):
            context.step_count = step + 1
            logger.info(f"Agent step {step + 1}/{self._max_steps}")

            response: LLMResponse = await self._llm.complete(
                messages=context.history,
                tools=tools,
                system=context.system_prompt,
            )

            # Add assistant response to history
            context.history.append(response.assistant_message)

            if response.stop_reason == "end_turn":
                logger.info(f"Agent finished after {step + 1} step(s)")
                if executed_tools:
                    summary = "\n\n---\nActions taken: " + ", ".join(executed_tools)
                    return response.text + summary
                return response.text

            if response.stop_reason == "tool_use":
                tool_calls = response.tool_calls
                logger.info(f"Agent requesting {len(tool_calls)} tool call(s): {[tc.name for tc in tool_calls]}")
                executed_tools.extend(tc.name for tc in tool_calls)

                results = await self._registry.execute_all(tool_calls)
                context.add_tool_results(results)
                continue

            # Unexpected stop reason
            logger.warning(f"Unexpected stop reason: {response.stop_reason}")
            return response.text or f"Agent stopped unexpectedly (reason: {response.stop_reason})"

        logger.warning(f"Agent reached step limit ({self._max_steps})")
        return (
            f"I reached the maximum step limit ({self._max_steps}) without completing the task. "
            "Please try a simpler request or increase MAX_STEPS."
        )
