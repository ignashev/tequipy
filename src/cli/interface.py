"""Interactive CLI for the Tequipy AI Agent."""

from __future__ import annotations

import logging
from typing import Any

from rich.console import Console
from rich.panel import Panel
from rich.text import Text

from src.agent.loop import AgentLoop
from src.types import AgentContext

logger = logging.getLogger(__name__)
console = Console()


def _setup_logging(log_level: str) -> None:
    logging.basicConfig(
        level=getattr(logging, log_level.upper(), logging.INFO),
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        datefmt="%H:%M:%S",
    )


async def run_cli(loop: AgentLoop, log_level: str = "INFO") -> None:
    """Run the interactive REPL."""
    _setup_logging(log_level)

    console.print(
        Panel(
            Text.assemble(
                ("Tequipy AI Agent", "bold cyan"),
                "\nType your request in natural language. Type ",
                ("exit", "bold"),
                " or ",
                ("quit", "bold"),
                " to stop.",
            ),
            title="Welcome",
            border_style="cyan",
        )
    )

    context = AgentContext(
        system_prompt=(
            "You are a helpful workplace AI assistant with access to Slack, Google Calendar, "
            "Jira, and Gmail tools."
        )
    )

    while True:
        try:
            user_input = console.input("[bold green]> [/bold green]").strip()
        except (EOFError, KeyboardInterrupt):
            console.print("\n[dim]Goodbye![/dim]")
            break

        if not user_input:
            continue
        if user_input.lower() in {"exit", "quit"}:
            console.print("[dim]Goodbye![/dim]")
            break

        console.print()
        with console.status("[dim]Thinking...[/dim]", spinner="dots"):
            try:
                response = await loop.run(user_input, context=context)
            except Exception as exc:
                logger.error(f"Agent error: {exc}")
                console.print(f"[red]Error:[/red] {exc}")
                continue

        console.print(
            Panel(
                response,
                title="[bold blue]Agent Response[/bold blue]",
                border_style="blue",
            )
        )
        console.print()
