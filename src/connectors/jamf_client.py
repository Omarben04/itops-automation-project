"""Jamf Pro connector (Jamf Pro API).

Auth: OAuth2 client-credentials (API Roles & Clients in Jamf Pro >= 10.49).
Provides macOS device lookup by user and a safe remediation (recon/redeploy).
Falls back to data/mock/jamf_computers.json in DRY_RUN mode.
"""
import json
from pathlib import Path
from typing import Any, Dict, Optional

from ..core import http
from ..core.config import Settings
from ..core.logger import get_logger

log = get_logger("jamf")


class JamfClient:
    def __init__(self, settings: Settings):
        self.s = settings
        self.base = settings.jamf_base_url.rstrip("/")
        self._token: Optional[str] = None
        self._mock_path = Path(settings.mock_data_dir) / "jamf_computers.json"

    def _get_token(self) -> str:
        if self._token:
            return self._token
        resp = http.request(
            "POST", f"{self.base}/api/oauth/token",
            data={
                "client_id": self.s.jamf_client_id,
                "client_secret": self.s.jamf_client_secret,
                "grant_type": "client_credentials",
            },
            headers={"Content-Type": "application/x-www-form-urlencoded"},
        )
        resp.raise_for_status()
        self._token = resp.json()["access_token"]
        return self._token

    def find_device_by_user(self, user_email: str) -> Optional[Dict[str, Any]]:
        if self.s.dry_run:
            computers = json.loads(self._mock_path.read_text())
            return next((c for c in computers
                         if c["emailAddress"].lower() == user_email.lower()), None)

        headers = {"Authorization": f"Bearer {self._get_token()}", "Accept": "application/json"}
        resp = http.request(
            "GET", f"{self.base}/api/v1/computers-inventory",
            params={"section": "GENERAL,HARDWARE,USER_AND_LOCATION,SECURITY",
                    "filter": f'userAndLocation.email=="{user_email}"'},
            headers=headers,
        )
        resp.raise_for_status()
        results = resp.json().get("results", [])
        return self._normalise(results[0]) if results else None

    @staticmethod
    def _normalise(c: Dict[str, Any]) -> Dict[str, Any]:
        general = c.get("general", {})
        hardware = c.get("hardware", {})
        security = c.get("security", {})
        return {
            "source": "Jamf",
            "id": c.get("id"),
            "deviceName": general.get("name"),
            "os": hardware.get("osVersion") or "macOS",
            "userPrincipalName": c.get("userAndLocation", {}).get("email"),
            "compliant": security.get("gatekeeperStatus") not in (None, "DISABLED"),
            "lastSync": general.get("lastContactTime"),
            "encrypted": security.get("fileVault2Status") == "ALL_ENCRYPTED",
            "model": hardware.get("model"),
        }

    def redeploy_management(self, device_id: str) -> bool:
        """Re-send the management framework (safe macOS remediation)."""
        if self.s.dry_run:
            log.info("[DRY_RUN] would redeploy Jamf framework on %s", device_id)
            return True
        headers = {"Authorization": f"Bearer {self._get_token()}"}
        resp = http.request(
            "POST",
            f"{self.base}/api/v1/jamf-management-framework/redeploy/{device_id}",
            headers=headers,
        )
        ok = resp.status_code in (200, 202)
        log.info("Jamf redeploy on %s -> %s", device_id, resp.status_code)
        return ok
