"""Unit tests — run with `pytest`. No credentials required."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.module1_ticketing import triage  # noqa: E402
from src.module1_ticketing.enrichment import build_snapshot_comment  # noqa: E402


def test_triage_device_compliance():
    r = triage.classify("FileVault not compliant after update")
    assert r.category == "device_compliance"
    assert r.auto_remediable is True


def test_triage_security_is_highest():
    r = triage.classify("Phishing email flagged by Defender, possible malware")
    assert r.category == "security_alert"
    assert r.priority == "Highest"


def test_triage_priority_bump_on_urgency():
    r = triage.classify("VPN down for all users, urgent production issue")
    assert r.priority in ("High", "Highest")


def test_snapshot_no_device():
    msg = build_snapshot_comment("nobody@example.com", [])
    assert "no managed device" in msg.lower()


def test_snapshot_with_device():
    devices = [{"deviceName": "X1", "source": "Intune", "model": "Dell",
                "os": "Win11", "compliant": True, "encrypted": True,
                "lastSync": "2026-06-19"}]
    msg = build_snapshot_comment("a@example.com", devices)
    assert "X1" in msg and "Intune" in msg
