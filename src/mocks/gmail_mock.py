"""Mock Gmail API backend."""

from __future__ import annotations

import copy
import shutil
from datetime import datetime
from pathlib import Path
from typing import Any

from src.mocks.base import JSONStore, MockError, check_error_injection


_DT_FMT = "%Y-%m-%dT%H:%M:%S"


class MockGmail:
    """Simulates Gmail API with JSON persistence."""

    def __init__(self, data_dir: str) -> None:
        seed = Path(__file__).parent.parent.parent / "data" / "seed_gmail.json"
        store_path = Path(data_dir) / "gmail.json"
        if not store_path.exists():
            store_path.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(seed, store_path)
        self._store = JSONStore(str(store_path))

    # ------------------------------------------------------------------ #
    # Public API                                                           #
    # ------------------------------------------------------------------ #

    def send_email(
        self,
        to: list[str] | str,
        subject: str,
        body: str,
        sender: str = "bot@example.com",
    ) -> dict[str, Any]:
        """Send an email."""
        check_error_injection()
        recipients = [to] if isinstance(to, str) else to
        if not recipients:
            raise MockError("invalid_request", "At least one recipient required.")
        if not subject or not subject.strip():
            raise MockError("invalid_request", "Subject cannot be empty.")
        if not body or not body.strip():
            raise MockError("invalid_request", "Email body cannot be empty.")

        next_id = self._store.get("next_id", 1)
        next_thread_id = self._store.get("next_thread_id", 1)
        msg_id = f"MSG{next_id:03d}"
        thread_id = f"THR{next_thread_id:03d}"
        now = datetime.now().strftime(_DT_FMT)

        msg: dict[str, Any] = {
            "id": msg_id,
            "thread_id": thread_id,
            "from": sender,
            "to": recipients,
            "subject": subject,
            "body": body,
            "date": now,
            "read": True,
            "labels": ["sent"],
        }

        inbox = copy.deepcopy(self._store.get("inbox", []))
        inbox.append(msg)
        self._store.set("inbox", inbox)
        sent = copy.deepcopy(self._store.get("sent", []))
        sent.append(msg)
        self._store.set("sent", sent)
        self._store.set("next_id", next_id + 1)
        self._store.set("next_thread_id", next_thread_id + 1)
        return {"ok": True, "id": msg_id, "thread_id": thread_id}

    def list_inbox(self, max_results: int = 20, label: str = "inbox") -> dict[str, Any]:
        """List emails in inbox."""
        check_error_injection()
        if max_results <= 0:
            raise MockError("invalid_request", "max_results must be positive.")
        inbox: list[dict[str, Any]] = copy.deepcopy(self._store.get("inbox", []))
        filtered = [m for m in inbox if label in m.get("labels", [])]
        filtered.sort(key=lambda m: m["date"], reverse=True)
        return {"ok": True, "messages": filtered[:max_results], "total": len(filtered)}

    def search_threads(self, query: str) -> dict[str, Any]:
        """Search emails by subject or body content."""
        check_error_injection()
        if not query or not query.strip():
            raise MockError("invalid_request", "Search query cannot be empty.")
        q = query.lower()
        inbox: list[dict[str, Any]] = copy.deepcopy(self._store.get("inbox", []))
        hits = [
            m
            for m in inbox
            if q in m.get("subject", "").lower() or q in m.get("body", "").lower()
        ]
        # Group by thread
        threads: dict[str, list[dict[str, Any]]] = {}
        for msg in hits:
            tid = msg["thread_id"]
            threads.setdefault(tid, []).append(msg)
        result = [
            {"thread_id": tid, "messages": msgs, "count": len(msgs)}
            for tid, msgs in threads.items()
        ]
        return {"ok": True, "threads": result, "total": len(result)}

    def get_thread(self, thread_id: str) -> dict[str, Any]:
        """Get all messages in a thread."""
        check_error_injection()
        inbox: list[dict[str, Any]] = self._store.get("inbox", [])
        msgs = [m for m in inbox if m["thread_id"] == thread_id]
        if not msgs:
            raise MockError("thread_not_found", f"Thread '{thread_id}' not found.", 404)
        msgs.sort(key=lambda m: m["date"])
        return {"ok": True, "thread_id": thread_id, "messages": msgs, "count": len(msgs)}
