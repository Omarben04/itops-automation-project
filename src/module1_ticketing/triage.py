"""Ticket triage engine.

Rule-based classifier that assigns a category + priority to an incoming
ticket from its summary/description. Rules live in one place so they are
easy to audit and extend (and later swappable for an ML model without
touching the rest of the pipeline).
"""
import re
from dataclasses import dataclass
from typing import Dict, List, Tuple

# category -> (keywords, default priority, jira label, auto_remediable)
RULES: Dict[str, Dict] = {
    "account_access": {
        "keywords": ["password", "locked out", "mfa", "reset", "login", "sign in", "mot de passe"],
        "priority": "High",
        "label": "access",
        "auto_remediable": False,
    },
    "device_compliance": {
        "keywords": ["not compliant", "encryption", "filevault", "bitlocker", "update", "sync", "out of date"],
        "priority": "Medium",
        "label": "endpoint",
        "auto_remediable": True,
    },
    "software_install": {
        "keywords": ["install", "deploy", "application", "software", "licence", "license"],
        "priority": "Low",
        "label": "software",
        "auto_remediable": False,
    },
    "network": {
        "keywords": ["vpn", "wifi", "wi-fi", "network", "connexion", "dns", "slow"],
        "priority": "Medium",
        "label": "network",
        "auto_remediable": False,
    },
    "hardware": {
        "keywords": ["screen", "battery", "broken", "keyboard", "disk", "ram"],
        "priority": "Medium",
        "label": "hardware",
        "auto_remediable": False,
    },
    "security_alert": {
        "keywords": ["malware", "phishing", "edr", "defender", "suspicious", "breach", "ransomware"],
        "priority": "Highest",
        "label": "security",
        "auto_remediable": False,
    },
}

DEFAULT = {"category": "general", "priority": "Medium", "label": "triage",
           "auto_remediable": False}


@dataclass
class TriageResult:
    category: str
    priority: str
    label: str
    auto_remediable: bool
    score: int


def classify(summary: str, description: str = "") -> TriageResult:
    text = f"{summary} {description}".lower()
    best: Tuple[str, int] = ("general", 0)
    chosen = DEFAULT

    for category, rule in RULES.items():
        hits = sum(1 for kw in rule["keywords"] if kw in text)
        if hits > best[1]:
            best = (category, hits)
            chosen = {**rule, "category": category}

    # Escalate priority if multiple users / "all" / urgency words present
    if re.search(r"\b(all users|everyone|whole team|prod|production|urgent)\b", text):
        chosen = {**chosen, "priority": _bump(chosen["priority"])}

    return TriageResult(
        category=chosen.get("category", "general"),
        priority=chosen["priority"],
        label=chosen["label"],
        auto_remediable=chosen["auto_remediable"],
        score=best[1],
    )


_ORDER: List[str] = ["Low", "Medium", "High", "Highest"]


def _bump(p: str) -> str:
    try:
        i = _ORDER.index(p)
        return _ORDER[min(i + 1, len(_ORDER) - 1)]
    except ValueError:
        return p
