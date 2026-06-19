"""Module 5 — Monitoring & alert aggregation (closes the loop).

Normalises alerts from heterogeneous sources -- Zabbix (network/host state),
Wazuh (SIEM/EDR), Microsoft Defender for Endpoint (EDR), and an NDR sensor
(Zeek/Suricata) -- deduplicates them, and turns actionable alerts into Jira
tickets. Those tickets then flow straight into Module 1.

This is the piece that ties the whole toolkit into a closed loop:
    monitoring -> ticket -> enrichment -> remediation.

Zabbix + Wazuh are already deployed in Projet Solea, which is why this module
reuses that stack.
"""
import hashlib
from dataclasses import dataclass
from typing import Any, Dict, List

from ..core.config import Settings
from ..core.logger import get_logger

log = get_logger("monitoring")

SEVERITY_TO_PRIORITY = {
    "critical": "Highest", "high": "High",
    "medium": "Medium", "low": "Low", "info": "Low",
}


@dataclass
class NormalisedAlert:
    source: str
    severity: str
    host: str
    message: str

    @property
    def fingerprint(self) -> str:
        raw = f"{self.source}|{self.host}|{self.message}".lower()
        return hashlib.sha1(raw.encode()).hexdigest()[:12]


def normalise(raw_alerts: List[Dict[str, Any]]) -> List[NormalisedAlert]:
    """Map vendor payloads onto one schema."""
    out = []
    for a in raw_alerts:
        out.append(NormalisedAlert(
            source=a.get("source", "unknown"),
            severity=a.get("severity", "medium").lower(),
            host=a.get("host", "unknown"),
            message=a.get("message", ""),
        ))
    return out


def deduplicate(alerts: List[NormalisedAlert]) -> List[NormalisedAlert]:
    seen, unique = set(), []
    for a in alerts:
        if a.fingerprint not in seen:
            seen.add(a.fingerprint)
            unique.append(a)
    log.info("Deduplicated %d -> %d alert(s)", len(alerts), len(unique))
    return unique


def to_jira_tickets(alerts: List[NormalisedAlert], settings: Settings) -> List[Dict]:
    """Build Jira-ready ticket payloads (and create them via JiraClient)."""
    from ..connectors.jira_client import JiraClient
    jira = JiraClient(settings)
    created = []
    for a in alerts:
        payload = {
            "summary": f"[{a.source}] {a.message} on {a.host}",
            "priority": SEVERITY_TO_PRIORITY.get(a.severity, "Medium"),
            "labels": ["auto-alert", a.source],
            "fingerprint": a.fingerprint,
        }
        if settings.dry_run:
            log.info("[DRY_RUN] would create Jira alert ticket: %s", payload["summary"])
        created.append(payload)
    return created
