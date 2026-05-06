"""Unit tests for CLI run_once and run_cli."""
from __future__ import annotations

import logging
import tempfile
from pathlib import Path
from typing import Any
from unittest.mock import patch

import pytest

from src.agent.loop import AgentLoop
from src.cli.interface import _setup_logging, run_cli, run_once
from src.tools.registry import ToolRegistry
from src.types import ToolDefinition
from tests.conftest import MockLLMClient, make_text_response


async def _echo_handler(args: dict[str, Any]) -> dict[str, Any]:
    return {"echo": args.get("text", "")}


@pytest.fixture
def minimal_registry() -> ToolRegistry:
    reg = ToolRegistry()
    reg.register(
        "echo",
        ToolDefinition(
            name="echo",
            description="Echo",
            input_schema={"type": "object", "properties": {"text": {"type": "string"}}},
        ),
        _echo_handler,
    )
    return reg


def test_setup_logging_adds_file_handler() -> None:
    """_setup_logging adds a FileHandler when log_file is specified."""
    root_logger = logging.getLogger()
    handlers_before = list(root_logger.handlers)
    with tempfile.NamedTemporaryFile(suffix=".log", delete=False) as f:
        log_path = f.name
    try:
        _setup_logging("DEBUG", log_file=log_path)
        added = [h for h in root_logger.handlers if h not in handlers_before]
        assert any(isinstance(h, logging.FileHandler) for h in added)
    finally:
        for h in root_logger.handlers[:]:
            if h not in handlers_before:
                h.close()
                root_logger.removeHandler(h)
        Path(log_path).unlink(missing_ok=True)


@pytest.mark.asyncio
async def test_run_once_returns_response(minimal_registry: ToolRegistry) -> None:
    """run_once returns the agent's text response."""
    llm = MockLLMClient([make_text_response("Task complete!")])
    agent = AgentLoop(llm=llm, registry=minimal_registry, max_steps=5)
    result = await run_once(agent, "Do something")
    assert "Task complete!" in result


@pytest.mark.asyncio
async def test_run_once_error_path_reraises(minimal_registry: ToolRegistry) -> None:
    """run_once re-raises exceptions after logging."""

    class BrokenLLM:
        async def complete(self, **kwargs: Any) -> Any:
            raise RuntimeError("LLM connection failed")

    agent = AgentLoop(llm=BrokenLLM(), registry=minimal_registry, max_steps=5)
    with pytest.raises(RuntimeError, match="LLM connection failed"):
        await run_once(agent, "Anything")


# ------------------------------------------------------------------ #
# run_cli (interactive REPL) tests                                    #
# ------------------------------------------------------------------ #


@pytest.mark.asyncio
async def test_run_cli_exits_on_eof(minimal_registry: ToolRegistry) -> None:
    """run_cli exits cleanly when stdin raises EOFError (Ctrl-D)."""
    agent = AgentLoop(llm=MockLLMClient([]), registry=minimal_registry, max_steps=5)
    with patch("src.cli.interface.console") as mock_console:
        mock_console.input.side_effect = EOFError()
        await run_cli(agent)


@pytest.mark.asyncio
async def test_run_cli_exits_on_quit_command(minimal_registry: ToolRegistry) -> None:
    """run_cli exits cleanly when the user types 'quit'."""
    agent = AgentLoop(llm=MockLLMClient([]), registry=minimal_registry, max_steps=5)
    with patch("src.cli.interface.console") as mock_console:
        mock_console.input.return_value = "quit"
        await run_cli(agent)


@pytest.mark.asyncio
async def test_run_cli_skips_empty_input(minimal_registry: ToolRegistry) -> None:
    """run_cli ignores blank lines and continues the loop until exit."""
    agent = AgentLoop(llm=MockLLMClient([]), registry=minimal_registry, max_steps=5)
    with patch("src.cli.interface.console") as mock_console:
        mock_console.input.side_effect = ["", "  ", "exit"]
        await run_cli(agent)


@pytest.mark.asyncio
async def test_run_cli_processes_prompt_and_exits(minimal_registry: ToolRegistry) -> None:
    """run_cli invokes the agent loop on non-empty input and prints the response."""
    llm = MockLLMClient([make_text_response("Done!")])
    agent = AgentLoop(llm=llm, registry=minimal_registry, max_steps=5)
    with patch("src.cli.interface.console") as mock_console:
        mock_console.input.side_effect = ["hello world", "exit"]
        await run_cli(agent)


@pytest.mark.asyncio
async def test_run_cli_agent_error_continues(minimal_registry: ToolRegistry) -> None:
    """run_cli logs errors and continues the REPL rather than crashing."""
    call_count = 0

    class FlakeyLLM:
        async def complete(self, **kwargs: Any) -> Any:
            nonlocal call_count
            call_count += 1
            if call_count == 1:
                raise RuntimeError("transient failure")
            return make_text_response("recovered")

    agent = AgentLoop(llm=FlakeyLLM(), registry=minimal_registry, max_steps=5)
    with patch("src.cli.interface.console") as mock_console:
        mock_console.input.side_effect = ["first", "second", "exit"]
        await run_cli(agent)

    assert call_count == 2
