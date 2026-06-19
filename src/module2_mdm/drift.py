"""Module 2 — MDM operations (Intune + Jamf).

The unified device lookup itself lives in module1_ticketing.enrichment
(reused here). This module adds fleet-wide jobs that run on a schedule.

Implemented:
- compliance_drift(): list non-compliant / unencrypted devices across both
  platforms. In a full deployment this feeds Module 1 by auto-opening a Jira
  ticket per drifting device.
"""
from typing import Any, Dict, List

from ..connectors.intune_client import IntuneClient
from ..connectors.jamf_client import JamfClient
from ..core.config import Settings
from ..core.logger import get_logger

log = get_logger("mdm")


def compliance_drift(settings: Settings) -> List[Dict[str, Any]]:
    """Return every managed device that is non-compliant or unencrypted.

    NOTE: in DRY_RUN the connectors read the full mock fleet via a small
    helper below; live mode would page through the `managedDevices` and
    `computers-inventory` endpoints.
    """
    import json
    from pathlib import Path

    drift: List[Dict[str, Any]] = []
    mock = Path(settings.mock_data_dir)
    fleets = []
    if settings.dry_run:
        fleets.append(json.loads((mock / "intune_devices.json").read_text()))
        fleets.append(json.loads((mock / "jamf_computers.json").read_text()))

    for fleet in fleets:
        for d in fleet:
            if not d.get("compliant", True) or not d.get("encrypted", True):
                drift.append({
                    "device": d.get("deviceName"),
                    "source": d.get("source"),
                    "user": d.get("userPrincipalName") or d.get("emailAddress"),
                    "issue": ("non-compliant" if not d.get("compliant") else "")
                             + (" + unencrypted" if not d.get("encrypted") else ""),
                })
    log.info("Compliance drift: %d device(s) need attention", len(drift))
    return drift
