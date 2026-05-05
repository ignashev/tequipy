"""Mock Jira API backend."""

from __future__ import annotations

import copy
import shutil
from datetime import datetime
from pathlib import Path
from typing import Any

from src.mocks.base import JSONStore, MockError, check_error_injection


_DT_FMT = "%Y-%m-%dT%H:%M:%S"


class MockJira:
    """Simulates Jira project management API with JSON persistence."""

    def __init__(self, data_dir: str) -> None:
        seed = Path(__file__).parent.parent.parent / "data" / "seed_jira.json"
        store_path = Path(data_dir) / "jira.json"
        if not store_path.exists():
            store_path.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(seed, store_path)
        self._store = JSONStore(str(store_path))

    # ------------------------------------------------------------------ #
    # Public API                                                           #
    # ------------------------------------------------------------------ #

    def create_issue(
        self,
        title: str,
        description: str = "",
        assignee: str | None = None,
        priority: str = "Medium",
        labels: list[str] | None = None,
        project_key: str = "PROJ",
    ) -> dict[str, Any]:
        """Create a new Jira issue."""
        check_error_injection()
        if not title or not title.strip():
            raise MockError("invalid_request", "Issue title cannot be empty.")
        valid_priorities = self._store.get("valid_priorities", [])
        if priority not in valid_priorities:
            raise MockError(
                "invalid_priority",
                f"Priority '{priority}' is not valid. Use one of: {valid_priorities}",
            )

        next_id = self._store.get("next_id", 1)
        issue_id = f"{project_key}-{next_id}"
        now = datetime.now().strftime(_DT_FMT)
        issue: dict[str, Any] = {
            "id": issue_id,
            "title": title,
            "description": description,
            "status": "Open",
            "assignee": assignee,
            "reporter": "bot",
            "priority": priority,
            "created": now,
            "updated": now,
            "labels": labels or [],
        }
        issues: list[dict[str, Any]] = copy.deepcopy(self._store.get("issues", []))
        issues.append(issue)
        self._store.set("issues", issues)
        self._store.set("next_id", next_id + 1)
        return {"ok": True, "issue": issue}

    def get_issue(self, issue_id: str) -> dict[str, Any]:
        """Get a single issue by ID."""
        check_error_injection()
        issue = self._find_issue(issue_id)
        if issue is None:
            raise MockError("issue_not_found", f"Issue '{issue_id}' not found.", 404)
        return {"ok": True, "issue": issue}

    def assign_issue(self, issue_id: str, assignee: str) -> dict[str, Any]:
        """Assign an issue to a user."""
        check_error_injection()
        if not assignee or not assignee.strip():
            raise MockError("invalid_request", "Assignee cannot be empty.")
        issues = self._get_issues()
        for issue in issues:
            if issue["id"] == issue_id:
                issue["assignee"] = assignee
                issue["updated"] = datetime.now().strftime(_DT_FMT)
                self._store.set("issues", issues)
                return {"ok": True, "issue": issue}
        raise MockError("issue_not_found", f"Issue '{issue_id}' not found.", 404)

    def update_status(self, issue_id: str, status: str) -> dict[str, Any]:
        """Transition an issue to a new status."""
        check_error_injection()
        valid_statuses = self._store.get("valid_statuses", [])
        if status not in valid_statuses:
            raise MockError(
                "invalid_status",
                f"Status '{status}' is not valid. Use one of: {valid_statuses}",
            )
        issues = self._get_issues()
        for issue in issues:
            if issue["id"] == issue_id:
                issue["status"] = status
                issue["updated"] = datetime.now().strftime(_DT_FMT)
                self._store.set("issues", issues)
                return {"ok": True, "issue": issue}
        raise MockError("issue_not_found", f"Issue '{issue_id}' not found.", 404)

    def list_issues(
        self,
        assignee: str | None = None,
        status: str | None = None,
        project_key: str | None = None,
    ) -> dict[str, Any]:
        """List issues with optional filters."""
        check_error_injection()
        issues = copy.deepcopy(self._get_issues())
        if assignee:
            issues = [i for i in issues if i.get("assignee") == assignee]
        if status:
            issues = [i for i in issues if i.get("status") == status]
        if project_key:
            issues = [i for i in issues if i["id"].startswith(project_key)]
        return {"ok": True, "issues": issues, "total": len(issues)}

    # ------------------------------------------------------------------ #
    # Private helpers                                                      #
    # ------------------------------------------------------------------ #

    def _get_issues(self) -> list[dict[str, Any]]:
        return copy.deepcopy(self._store.get("issues", []))

    def _find_issue(self, issue_id: str) -> dict[str, Any] | None:
        for issue in self._store.get("issues", []):
            if issue["id"] == issue_id:
                return dict(issue)
        return None
