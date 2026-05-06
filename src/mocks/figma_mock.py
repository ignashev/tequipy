"""Mock Figma API backend."""

from __future__ import annotations

import copy
import shutil
from datetime import datetime
from pathlib import Path
from typing import Any

from src.mocks.base import JSONStore, MockError, check_error_injection


_DT_FMT = "%Y-%m-%dT%H:%M:%S"


class MockFigma:
    """Simulates Figma API with JSON persistence."""

    def __init__(self, data_dir: str) -> None:
        seed = Path(__file__).parent.parent.parent / "data" / "seed_figma.json"
        store_path = Path(data_dir) / "figma.json"
        if not store_path.exists():
            store_path.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(seed, store_path)
        self._store = JSONStore(str(store_path))

    # ------------------------------------------------------------------ #
    # Public API                                                           #
    # ------------------------------------------------------------------ #

    def get_file_info(self, file_id: str) -> dict[str, Any]:
        """Return metadata for a Figma file."""
        check_error_injection()
        files: dict[str, Any] = self._store.get("files", {})
        file = files.get(file_id)
        if file is None:
            raise MockError("file_not_found", f"File '{file_id}' not found.", 404)
        return {"ok": True, "file": dict(file)}

    def add_comment(self, file_id: str, message: str, user: str = "bot") -> dict[str, Any]:
        """Add a comment to a Figma file."""
        check_error_injection()
        files: dict[str, Any] = self._store.get("files", {})
        if file_id not in files:
            raise MockError("file_not_found", f"File '{file_id}' not found.", 404)
        if not message or not message.strip():
            raise MockError("invalid_request", "Comment message cannot be empty.")

        next_id = self._store.get("next_comment_id", 1)
        comment_id = f"CMT{next_id:03d}"
        now = datetime.now().strftime(_DT_FMT)
        comment: dict[str, Any] = {
            "id": comment_id,
            "file_id": file_id,
            "user": user,
            "message": message,
            "created_at": now,
        }
        all_comments: dict[str, list[dict[str, Any]]] = copy.deepcopy(
            self._store.get("comments", {})
        )
        all_comments.setdefault(file_id, []).append(comment)
        self._store.set("comments", all_comments)
        self._store.set("next_comment_id", next_id + 1)
        return {"ok": True, "comment": comment}

    def list_comments(self, file_id: str) -> dict[str, Any]:
        """List all comments on a Figma file."""
        check_error_injection()
        files: dict[str, Any] = self._store.get("files", {})
        if file_id not in files:
            raise MockError("file_not_found", f"File '{file_id}' not found.", 404)
        all_comments: dict[str, list[dict[str, Any]]] = self._store.get("comments", {})
        comments = copy.deepcopy(all_comments.get(file_id, []))
        return {"ok": True, "file_id": file_id, "comments": comments, "total": len(comments)}
