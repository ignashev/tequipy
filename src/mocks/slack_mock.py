"""Mock Slack API backend."""

from __future__ import annotations

import copy
import shutil
from pathlib import Path
from typing import Any

from src.mocks.base import JSONStore, MockError, check_error_injection, ts_now


class MockSlack:
    """Simulates Slack workspace API with JSON persistence."""

    def __init__(self, data_dir: str) -> None:
        seed = Path(__file__).parent.parent.parent / "data" / "seed_slack.json"
        store_path = Path(data_dir) / "slack.json"
        if not store_path.exists():
            store_path.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(seed, store_path)
        self._store = JSONStore(str(store_path))

    # ------------------------------------------------------------------ #
    # Public API                                                           #
    # ------------------------------------------------------------------ #

    def send_message(self, channel: str, text: str, user: str = "bot") -> dict[str, Any]:
        """Post a message to a channel."""
        check_error_injection()
        channel_name = channel.lstrip("#")
        ch = self._find_channel_by_name(channel_name)
        if ch is None:
            raise MockError("channel_not_found", f"Channel '{channel}' not found.", 404)
        if not text or not text.strip():
            raise MockError("invalid_request", "Message text cannot be empty.")

        ts = ts_now()
        msg: dict[str, Any] = {
            "ts": ts,
            "channel": ch["id"],
            "channel_name": ch["name"],
            "user": user,
            "text": text,
        }
        messages: list[dict[str, Any]] = copy.deepcopy(self._store.get("messages", []))
        messages.append(msg)
        self._store.set("messages", messages)
        return {"ok": True, "ts": ts, "channel": ch["id"]}

    def list_channels(self) -> dict[str, Any]:
        """List all channels in the workspace."""
        check_error_injection()
        return {"ok": True, "channels": self._store.get("channels", [])}

    def search_messages(self, query: str) -> dict[str, Any]:
        """Search messages containing the query string."""
        check_error_injection()
        if not query or not query.strip():
            raise MockError("invalid_request", "Search query cannot be empty.")
        q = query.lower()
        messages: list[dict[str, Any]] = self._store.get("messages", [])
        hits = [m for m in messages if q in m.get("text", "").lower()]
        return {"ok": True, "messages": hits, "total": len(hits)}

    def get_user(self, username: str) -> dict[str, Any]:
        """Get user info by username."""
        check_error_injection()
        users: dict[str, Any] = self._store.get("users", {})
        user = users.get(username)
        if user is None:
            raise MockError("user_not_found", f"User '{username}' not found.", 404)
        return {"ok": True, "user": user}

    # ------------------------------------------------------------------ #
    # Private helpers                                                      #
    # ------------------------------------------------------------------ #

    def _find_channel_by_name(self, name: str) -> dict[str, Any] | None:
        channels: list[dict[str, Any]] = self._store.get("channels", [])
        for ch in channels:
            if ch["name"] == name:
                return ch
        return None
