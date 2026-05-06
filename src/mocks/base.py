"""Base classes and JSON persistence for mock backends."""

from __future__ import annotations

import json
import os
import time
from pathlib import Path
from typing import Any, Protocol, runtime_checkable


class JSONStore:
    """Simple JSON file-backed store with in-memory cache."""

    def __init__(self, file_path: str) -> None:
        self._path = Path(file_path)
        self._data: dict[str, Any] = {}
        self._load()

    def _load(self) -> None:
        if self._path.exists():
            with open(self._path) as f:
                self._data = json.load(f)
        else:
            self._data = {}

    def save(self) -> None:
        self._path.parent.mkdir(parents=True, exist_ok=True)
        with open(self._path, "w") as f:
            json.dump(self._data, f, indent=2)

    def get(self, key: str, default: Any = None) -> Any:
        return self._data.get(key, default)

    def set(self, key: str, value: Any) -> None:
        self._data[key] = value
        self.save()

    def update(self, key: str, value: Any) -> None:
        self.set(key, value)

    @property
    def data(self) -> dict[str, Any]:
        return self._data


class MockError(Exception):
    """Raised by mocks to simulate API errors."""

    def __init__(self, code: str, message: str, status: int = 400) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.status = status


def check_error_injection() -> None:
    """Check env vars for injected errors; raise MockError if set."""
    mode = os.environ.get("MOCK_ERROR_MODE", "").lower()
    if mode == "rate_limit":
        raise MockError("rate_limit_exceeded", "Rate limit exceeded. Retry after 60s.", 429)
    elif mode == "timeout":
        import asyncio
        # We raise to simulate timeout rather than actually sleeping
        raise MockError("timeout", "Request timed out.", 408)
    elif mode == "server_error":
        raise MockError("internal_error", "Internal server error.", 500)


def ts_now() -> str:
    """Return current Unix timestamp as string (Slack-style)."""
    return f"{time.time():.6f}"


@runtime_checkable
class SlackService(Protocol):
    def send_message(self, channel: str, text: str, user: str = "bot") -> dict[str, Any]: ...
    def list_channels(self) -> dict[str, Any]: ...
    def search_messages(self, query: str) -> dict[str, Any]: ...
    def get_user(self, username: str) -> dict[str, Any]: ...


@runtime_checkable
class JiraService(Protocol):
    def create_issue(self, title: str, description: str = "", assignee: str | None = None,
                     priority: str = "Medium", labels: list[str] | None = None,
                     project_key: str = "PROJ") -> dict[str, Any]: ...
    def get_issue(self, issue_id: str) -> dict[str, Any]: ...
    def assign_issue(self, issue_id: str, assignee: str) -> dict[str, Any]: ...
    def update_status(self, issue_id: str, status: str) -> dict[str, Any]: ...
    def list_issues(self, assignee: str | None = None, status: str | None = None,
                    project_key: str | None = None) -> dict[str, Any]: ...


@runtime_checkable
class CalendarService(Protocol):
    def list_events(self, time_min: str | None = None, time_max: str | None = None) -> dict[str, Any]: ...
    def create_event(self, title: str, start: str, end: str,
                     attendees: list[str] | None = None, description: str = "") -> dict[str, Any]: ...
    def find_free_slot(self, duration_minutes: int, time_min: str, time_max: str,
                       working_hours_start: int = 9, working_hours_end: int = 18) -> dict[str, Any]: ...


@runtime_checkable
class GmailService(Protocol):
    def send_email(self, to: list[str] | str, subject: str, body: str,
                   sender: str = "bot@example.com") -> dict[str, Any]: ...
    def list_inbox(self, max_results: int = 20, label: str = "inbox") -> dict[str, Any]: ...
    def search_threads(self, query: str) -> dict[str, Any]: ...
    def get_thread(self, thread_id: str) -> dict[str, Any]: ...


@runtime_checkable
class FigmaService(Protocol):
    def get_file_info(self, file_id: str) -> dict[str, Any]: ...
    def add_comment(self, file_id: str, message: str, user: str = "bot") -> dict[str, Any]: ...
    def list_comments(self, file_id: str) -> dict[str, Any]: ...
