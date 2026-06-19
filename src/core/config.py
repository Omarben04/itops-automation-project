"""Configuration loader.

Reads `config/config.yaml` for behaviour and pulls all secrets from
environment variables (never hard-coded). Supports a global DRY_RUN flag so
the whole toolkit can be cloned and executed safely with zero credentials.
"""
import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict

try:
    import yaml
except ImportError:  # graceful fallback so `--help` works without deps
    yaml = None

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_CONFIG_PATH = ROOT / "config" / "config.yaml"


def _env_bool(name: str, default: bool) -> bool:
    val = os.getenv(name)
    if val is None:
        return default
    return val.strip().lower() in {"1", "true", "yes", "on"}


@dataclass
class Settings:
    """Runtime settings resolved from YAML + environment."""

    dry_run: bool = True
    mock_data_dir: str = str(ROOT / "data" / "mock")

    # Jira
    jira_base_url: str = ""
    jira_user: str = ""
    jira_token: str = ""
    jira_project_key: str = "IT"

    # Microsoft Graph (Intune)
    graph_tenant_id: str = ""
    graph_client_id: str = ""
    graph_client_secret: str = ""

    # Jamf Pro
    jamf_base_url: str = ""
    jamf_client_id: str = ""
    jamf_client_secret: str = ""

    raw: Dict[str, Any] = field(default_factory=dict)


def load_settings(path: str | Path = DEFAULT_CONFIG_PATH) -> Settings:
    raw: Dict[str, Any] = {}
    path = Path(path)
    if yaml and path.exists():
        raw = yaml.safe_load(path.read_text()) or {}

    return Settings(
        dry_run=_env_bool("DRY_RUN", raw.get("dry_run", True)),
        mock_data_dir=os.getenv("MOCK_DATA_DIR", raw.get("mock_data_dir", str(ROOT / "data" / "mock"))),
        jira_base_url=os.getenv("JIRA_BASE_URL", ""),
        jira_user=os.getenv("JIRA_USER", ""),
        jira_token=os.getenv("JIRA_TOKEN", ""),
        jira_project_key=os.getenv("JIRA_PROJECT_KEY", raw.get("jira_project_key", "IT")),
        graph_tenant_id=os.getenv("GRAPH_TENANT_ID", ""),
        graph_client_id=os.getenv("GRAPH_CLIENT_ID", ""),
        graph_client_secret=os.getenv("GRAPH_CLIENT_SECRET", ""),
        jamf_base_url=os.getenv("JAMF_BASE_URL", ""),
        jamf_client_id=os.getenv("JAMF_CLIENT_ID", ""),
        jamf_client_secret=os.getenv("JAMF_CLIENT_SECRET", ""),
        raw=raw,
    )
