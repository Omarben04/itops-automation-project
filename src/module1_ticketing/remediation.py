"""Safe, reversible auto-remediation.

Only a deliberately small, *idempotent and non-destructive* set of actions is
allowed to run automatically (e.g. forcing a device check-in). Anything risky
stays human-in-the-loop. This conservative scope is a feature, not a
limitation -- it builds trust before widening automation.
"""
from typing import Any, Dict, List

from ..connectors.intune_client import IntuneClient
from ..connectors.jamf_client import JamfClient
from ..core.logger import get_logger

log = get_logger("remediation")

# Categories we are comfortable auto-actioning, mapped to the action taken.
AUTO_ACTIONS = {
    "device_compliance": "force_sync",
}


def attempt(category: str, devices: List[Dict[str, Any]],
            intune: IntuneClient, jamf: JamfClient) -> Dict[str, Any]:
    """Run a safe remediation if the category allows it.

    Returns a result dict describing what happened (for the audit log + Jira
    comment).
    """
    action = AUTO_ACTIONS.get(category)
    if not action:
        return {"actioned": False, "reason": "category not auto-remediable"}

    results = []
    for d in devices:
        if action == "force_sync":
            if d["source"] == "Intune":
                ok = intune.sync_device(d["id"])
            elif d["source"] == "Jamf":
                ok = jamf.redeploy_management(d["id"])
            else:
                ok = False
            results.append({"device": d.get("deviceName"), "action": action, "ok": ok})

    summary = (f"🔧 Auto-remediation '{action}' attempted on "
               f"{len(results)} device(s).")
    log.info(summary)
    return {"actioned": True, "action": action, "results": results, "summary": summary}
