"""Device enrichment -- the headline feature of Module 1.

Given a ticket reporter, looks the user up across Intune (Windows) and Jamf
(macOS), then posts a single consolidated device snapshot as a Jira comment.
This removes the manual console lookup a technician does on almost every
endpoint ticket.
"""
from typing import Any, Dict, List, Optional

from ..connectors.intune_client import IntuneClient
from ..connectors.jamf_client import JamfClient
from ..core.logger import get_logger

log = get_logger("enrichment")


def find_user_devices(email: str, intune: IntuneClient,
                      jamf: JamfClient) -> List[Dict[str, Any]]:
    """Unified lookup across both MDM platforms."""
    found: List[Dict[str, Any]] = []
    for client in (intune, jamf):
        try:
            dev = client.find_device_by_user(email)
            if dev:
                found.append(dev)
        except Exception as exc:  # one platform failing must not break the run
            log.warning("Lookup failed on %s: %s", client.__class__.__name__, exc)
    return found


def _yn(value: Optional[bool]) -> str:
    if value is True:
        return "✅"
    if value is False:
        return "❌"
    return "—"


def build_snapshot_comment(email: str, devices: List[Dict[str, Any]]) -> str:
    """Render a human-readable device snapshot for the Jira comment."""
    if not devices:
        return (f"🔎 Auto-enrichment: no managed device found for *{email}* "
                f"in Intune or Jamf. The user may be on an unmanaged/BYOD device.")

    lines = [f"🔎 *Auto-enrichment — devices for {email}*", ""]
    for d in devices:
        lines.append(
            f"• *{d.get('deviceName', 'unknown')}* ({d.get('source')}) — "
            f"{d.get('model', '?')} / {d.get('os', '?')}\n"
            f"    Compliant: {_yn(d.get('compliant'))}  "
            f"Encrypted: {_yn(d.get('encrypted'))}  "
            f"Last sync: {d.get('lastSync', '—')}"
        )
    lines.append("")
    lines.append("_Posted automatically by IT Ops Automation Toolkit._")
    return "\n".join(lines)


def enrich_ticket(ticket: Dict[str, Any], intune: IntuneClient,
                  jamf: JamfClient) -> Dict[str, Any]:
    """Return enrichment payload: the comment text + raw device data."""
    email = (ticket.get("fields", {})
                   .get("reporter", {})
                   .get("emailAddress", ""))
    devices = find_user_devices(email, intune, jamf) if email else []
    comment = build_snapshot_comment(email, devices)
    return {"email": email, "devices": devices, "comment": comment}
