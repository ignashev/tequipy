"""Tequipy AI Agent — CLI entry point."""

from __future__ import annotations

import argparse
import asyncio
import sys
from pathlib import Path

# Ensure src/ is importable when running as a script
sys.path.insert(0, str(Path(__file__).parent))

from src.cli.interface import run_cli, run_once
from src.config import Settings, get_settings
from src.agent.loop import AgentLoop
from src.llm.client import create_llm_client
from src.mocks.calendar_mock import MockCalendar
from src.mocks.figma_mock import MockFigma
from src.mocks.gmail_mock import MockGmail
from src.mocks.jira_mock import MockJira
from src.mocks.slack_mock import MockSlack
from src.tools.calendar_tools import register_calendar_tools
from src.tools.figma_tools import register_figma_tools
from src.tools.gmail_tools import register_gmail_tools
from src.tools.jira_tools import register_jira_tools
from src.tools.registry import ToolRegistry
from src.tools.slack_tools import register_slack_tools
from src.tools.utility_tools import register_utility_tools


def build_registry(settings: Settings) -> ToolRegistry:
    """Instantiate mocks and wire up the tool registry."""
    data_dir = settings.data_dir

    slack = MockSlack(data_dir)
    calendar = MockCalendar(data_dir)
    jira = MockJira(data_dir)
    gmail = MockGmail(data_dir)
    figma = MockFigma(data_dir)

    registry = ToolRegistry()
    register_slack_tools(registry, slack)
    register_calendar_tools(registry, calendar)
    register_jira_tools(registry, jira)
    register_gmail_tools(registry, gmail)
    register_figma_tools(registry, figma)
    register_utility_tools(registry)
    return registry


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Tequipy AI Agent")
    parser.add_argument(
        "--prompt", "-p", metavar="TEXT",
        help="Run a single prompt and exit (non-interactive)",
    )
    return parser.parse_args()


async def main() -> None:
    args = parse_args()
    settings = get_settings()
    registry = build_registry(settings)
    llm = create_llm_client(settings)
    agent_loop = AgentLoop(llm=llm, registry=registry, max_steps=settings.max_steps)
    if args.prompt:
        await run_once(agent_loop, args.prompt, log_level=settings.log_level, log_file=settings.log_file)
    else:
        await run_cli(agent_loop, log_level=settings.log_level, log_file=settings.log_file)


if __name__ == "__main__":
    asyncio.run(main())
