"""Shared types used across the agent system."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class ToolDefinition:
    """Describes a tool that can be called by the LLM."""

    name: str
    description: str
    input_schema: dict[str, Any]

    def to_claude_tool(self) -> dict[str, Any]:
        """Convert to Claude API tool format."""
        return {
            "name": self.name,
            "description": self.description,
            "input_schema": self.input_schema,
        }

    def to_openai_tool(self) -> dict[str, Any]:
        """Convert to OpenAI / LM Studio tool format."""
        return {
            "type": "function",
            "function": {
                "name": self.name,
                "description": self.description,
                "parameters": self.input_schema,
            },
        }


@dataclass
class ToolCall:
    """A tool invocation requested by the LLM."""

    id: str
    name: str
    input: dict[str, Any]


@dataclass
class ToolResult:
    """Result of executing a tool call."""

    tool_use_id: str
    content: str
    is_error: bool = False

    def to_claude_result(self) -> dict[str, Any]:
        """Convert to Claude API tool result format."""
        return {
            "type": "tool_result",
            "tool_use_id": self.tool_use_id,
            "content": self.content,
            "is_error": self.is_error,
        }


@dataclass
class LLMResponse:
    """Normalized LLM response used by AgentLoop."""

    stop_reason: str  # "end_turn" | "tool_use"
    text: str
    tool_calls: list[ToolCall]
    assistant_message: dict[str, Any]  # pre-built history entry


@dataclass
class AgentContext:
    """Manages conversation history and system prompt for the agent."""

    system_prompt: str
    history: list[dict[str, Any]] = field(default_factory=list)
    step_count: int = 0

    def add_user_message(self, text: str) -> None:
        self.history.append({"role": "user", "content": text})

    def add_assistant_message(self, content: Any) -> None:
        self.history.append({"role": "assistant", "content": content})

    def add_tool_results(self, results: list[ToolResult]) -> None:
        for r in results:
            self.history.append(
                {
                    "role": "tool",
                    "tool_call_id": r.tool_use_id,
                    "content": r.content,
                }
            )

    def reset(self) -> None:
        self.history.clear()
        self.step_count = 0
