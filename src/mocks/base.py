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
