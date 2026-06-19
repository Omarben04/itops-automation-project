"""Module 3 — Backup-as-code to Azure Blob Storage.

Exports critical configuration (AD objects, Intune/Jamf policies) to versioned
JSON snapshots and uploads them to an immutable Azure Blob container. Immutable
+ versioned storage protects backups against ransomware tampering -- a strong
argument in a genomics / healthcare environment.

DRY_RUN writes snapshots locally to ./backups/ instead of uploading.
"""
import datetime as dt
import gzip
import json
from pathlib import Path
from typing import Any, Dict

from ..core.config import Settings
from ..core.logger import get_logger

log = get_logger("backup")


def _timestamp() -> str:
    return dt.datetime.utcnow().strftime("%Y%m%dT%H%M%SZ")


def snapshot(name: str, payload: Dict[str, Any]) -> bytes:
    """Serialise + gzip a config snapshot."""
    body = json.dumps(payload, indent=2, default=str).encode()
    return gzip.compress(body)


def backup_config(settings: Settings, name: str, payload: Dict[str, Any]) -> str:
    """Store one snapshot. Returns the blob path / local path."""
    blob = settings.dry_run
    ts = _timestamp()
    blob_path = f"config-backups/{name}/{ts}.json.gz"
    data = snapshot(name, payload)

    if blob:
        out_dir = Path("backups") / name
        out_dir.mkdir(parents=True, exist_ok=True)
        out = out_dir / f"{ts}.json.gz"
        out.write_bytes(data)
        log.info("[DRY_RUN] wrote %d bytes to %s", len(data), out)
        return str(out)

    # --- live: Azure Blob upload (requires azure-storage-blob) ---
    from azure.storage.blob import BlobServiceClient  # noqa: deferred import
    conn = __import__("os").environ["AZURE_STORAGE_CONNECTION_STRING"]
    container = __import__("os").environ.get("AZURE_BACKUP_CONTAINER", "itops-backups")
    svc = BlobServiceClient.from_connection_string(conn)
    client = svc.get_blob_client(container=container, blob=blob_path)
    client.upload_blob(data, overwrite=False)  # versioning + immutability on container
    log.info("Uploaded snapshot to azure://%s/%s", container, blob_path)
    return blob_path
