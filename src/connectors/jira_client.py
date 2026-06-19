"""Jira Cloud connector (REST API v3).

Supports the operations Module 1 needs: search open tickets, read a ticket,
add a comment, set fields (priority/labels) and transition status.

In DRY_RUN mode it reads tickets from data/mock/jira_tickets.json and prints
what *would* be written, so the whole pipeline is demonstrable offline.
"""
import json
from pathlib import Path
from typing import Any, Dict, List

from ..core import http
from ..core.config import Settings
from ..core.logger import get_logger

log = get_logger("jira")


class JiraClient:
    def __init__(self, settings: Settings):
        self.s = settings
        self.base = settings.jira_base_url.rstrip("/")
        self.auth = (settings.jira_user, settings.jira_token)
        self._mock_path = Path(settings.mock_data_dir) / "jira_tickets.json"

    # ----- reads -------------------------------------------------------
    def search_open_tickets(self, project_key: str | None = None) -> List[Dict[str, Any]]:
        project_key = project_key or self.s.jira_project_key
        if self.s.dry_run:
            tickets = json.loads(self._mock_path.read_text())
            return [t for t in tickets if t["fields"]["status"] == "Open"]

        jql = f'project = {project_key} AND statusCategory != Done ORDER BY created DESC'
        resp = http.request(
            "GET", f"{self.base}/rest/api/3/search",
            params={"jql": jql, "maxResults": 50},
            auth=self.auth, headers={"Accept": "application/json"},
        )
        resp.raise_for_status()
        return resp.json().get("issues", [])

    # ----- writes ------------------------------------------------------
    def add_comment(self, issue_key: str, body_markdown: str) -> None:
        if self.s.dry_run:
            log.info("[DRY_RUN] would comment on %s:\n%s", issue_key, body_markdown)
            return
        payload = {
            "body": {
                "type": "doc", "version": 1,
                "content": [{
                    "type": "paragraph",
                    "content": [{"type": "text", "text": body_markdown}],
                }],
            }
        }
        resp = http.request(
            "POST", f"{self.base}/rest/api/3/issue/{issue_key}/comment",
            json=payload, auth=self.auth,
            headers={"Content-Type": "application/json"},
        )
        resp.raise_for_status()
        log.info("Commented on %s", issue_key)

    def update_fields(self, issue_key: str, *, priority: str | None = None,
                      labels: List[str] | None = None) -> None:
        fields: Dict[str, Any] = {}
        if priority:
            fields["priority"] = {"name": priority}
        if labels:
            fields["labels"] = labels
        if not fields:
            return
        if self.s.dry_run:
            log.info("[DRY_RUN] would update %s -> %s", issue_key, fields)
            return
        resp = http.request(
            "PUT", f"{self.base}/rest/api/3/issue/{issue_key}",
            json={"fields": fields}, auth=self.auth,
            headers={"Content-Type": "application/json"},
        )
        resp.raise_for_status()
        log.info("Updated %s fields", issue_key)

    def transition(self, issue_key: str, transition_name: str) -> None:
        if self.s.dry_run:
            log.info("[DRY_RUN] would transition %s -> %s", issue_key, transition_name)
            return
        # Resolve transition id
        resp = http.request(
            "GET", f"{self.base}/rest/api/3/issue/{issue_key}/transitions",
            auth=self.auth, headers={"Accept": "application/json"},
        )
        resp.raise_for_status()
        tid = next((t["id"] for t in resp.json().get("transitions", [])
                    if t["name"].lower() == transition_name.lower()), None)
        if not tid:
            log.warning("Transition '%s' not found for %s", transition_name, issue_key)
            return
        http.request(
            "POST", f"{self.base}/rest/api/3/issue/{issue_key}/transitions",
            json={"transition": {"id": tid}}, auth=self.auth,
            headers={"Content-Type": "application/json"},
        ).raise_for_status()
        log.info("Transitioned %s -> %s", issue_key, transition_name)
