"""Microsoft Intune connector via Microsoft Graph API.

Auth: OAuth2 client-credentials flow (app registration with
DeviceManagementManagedDevices.Read.All / .ReadWrite.All).

Provides device lookup by user and a safe remediation action (sync).
Falls back to data/mock/intune_devices.json in DRY_RUN mode.
"""
import json
from pathlib import Path
from typing import Any, Dict, Optional

from ..core import http
from ..core.config import Settings
from ..core.logger import get_logger

log = get_logger("intune")

GRAPH = "https://graph.microsoft.com/v1.0"
TOKEN_URL = "https://login.microsoftonline.com/{tenant}/oauth2/v2.0/token"


class IntuneClient:
    def __init__(self, settings: Settings):
        self.s = settings
        self._token: Optional[str] = None
        self._mock_path = Path(settings.mock_data_dir) / "intune_devices.json"

    def _get_token(self) -> str:
        if self._token:
            return self._token
        url = TOKEN_URL.format(tenant=self.s.graph_tenant_id)
        resp = http.request(
            "POST", url,
            data={
                "client_id": self.s.graph_client_id,
                "client_secret": self.s.graph_client_secret,
                "scope": "https://graph.microsoft.com/.default",
                "grant_type": "client_credentials",
            },
            headers={"Content-Type": "application/x-www-form-urlencoded"},
        )
        resp.raise_for_status()
        self._token = resp.json()["access_token"]
        return self._token

    def find_device_by_user(self, user_email: str) -> Optional[Dict[str, Any]]:
        """Return a normalised device record for a user, or None."""
        if self.s.dry_run:
            devices = json.loads(self._mock_path.read_text())
            return next((d for d in devices
                         if d["userPrincipalName"].lower() == user_email.lower()), None)

        headers = {"Authorization": f"Bearer {self._get_token()}"}
        flt = f"userPrincipalName eq '{user_email}'"
        resp = http.request(
            "GET", f"{GRAPH}/deviceManagement/managedDevices",
            params={"$filter": flt}, headers=headers,
        )
        resp.raise_for_status()
        items = resp.json().get("value", [])
        return self._normalise(items[0]) if items else None

    @staticmethod
    def _normalise(d: Dict[str, Any]) -> Dict[str, Any]:
        return {
            "source": "Intune",
            "id": d.get("id"),
            "deviceName": d.get("deviceName"),
            "os": f"{d.get('operatingSystem')} {d.get('osVersion', '')}".strip(),
            "userPrincipalName": d.get("userPrincipalName"),
            "compliant": d.get("complianceState") == "compliant",
            "lastSync": d.get("lastSyncDateTime"),
            "encrypted": d.get("isEncrypted"),
            "model": d.get("model"),
        }

    def sync_device(self, device_id: str) -> bool:
        """Trigger a device check-in (safe, idempotent remediation)."""
        if self.s.dry_run:
            log.info("[DRY_RUN] would trigger Intune sync on device %s", device_id)
            return True
        headers = {"Authorization": f"Bearer {self._get_token()}"}
        resp = http.request(
            "POST",
            f"{GRAPH}/deviceManagement/managedDevices/{device_id}/syncDevice",
            headers=headers,
        )
        ok = resp.status_code in (200, 204)
        log.info("Intune sync on %s -> %s", device_id, resp.status_code)
        return ok
