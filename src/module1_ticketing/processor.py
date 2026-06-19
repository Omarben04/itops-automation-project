"""Module 1 orchestrator.

Ties triage -> enrichment -> remediation -> Jira write-back into one pass
over the open tickets. This is the function the scheduler/webhook calls.
"""
from typing import Any, Dict, List

from ..connectors.intune_client import IntuneClient
from ..connectors.jamf_client import JamfClient
from ..connectors.jira_client import JiraClient
from ..core.config import Settings
from ..core.logger import get_logger
from . import enrichment, remediation, triage

log = get_logger("processor")

PROCESSED_LABEL = "auto-processed"


class TicketProcessor:
    def __init__(self, settings: Settings):
        self.s = settings
        self.jira = JiraClient(settings)
        self.intune = IntuneClient(settings)
        self.jamf = JamfClient(settings)

    def run_once(self) -> List[Dict[str, Any]]:
        tickets = self.jira.search_open_tickets()
        log.info("Fetched %d open ticket(s)", len(tickets))
        report = []
        for t in tickets:
            report.append(self._process_one(t))
        return report

    def _process_one(self, ticket: Dict[str, Any]) -> Dict[str, Any]:
        key = ticket["key"]
        fields = ticket["fields"]
        labels = fields.get("labels", [])

        if PROCESSED_LABEL in labels:
            log.info("%s already processed, skipping", key)
            return {"key": key, "skipped": True}

        # 1) Triage
        tr = triage.classify(fields.get("summary", ""),
                             fields.get("description", ""))
        log.info("%s -> category=%s priority=%s (score=%d)",
                 key, tr.category, tr.priority, tr.score)

        # 2) Enrich with device data
        enr = enrichment.enrich_ticket(ticket, self.intune, self.jamf)
        self.jira.add_comment(key, enr["comment"])

        # 3) Update Jira fields (priority + labels)
        new_labels = list({*labels, tr.label, PROCESSED_LABEL})
        self.jira.update_fields(key, priority=tr.priority, labels=new_labels)

        # 4) Safe auto-remediation where allowed
        rem = {"actioned": False}
        if tr.auto_remediable and enr["devices"]:
            rem = remediation.attempt(tr.category, enr["devices"],
                                      self.intune, self.jamf)
            if rem.get("actioned"):
                self.jira.add_comment(key, rem["summary"])

        return {
            "key": key,
            "category": tr.category,
            "priority": tr.priority,
            "devices_found": len(enr["devices"]),
            "remediated": rem.get("actioned", False),
        }
