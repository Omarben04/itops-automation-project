"""Thin HTTP wrapper with retry + exponential backoff.

Centralises network handling so every connector benefits from the same
resilience (rate-limit handling, transient 5xx retries).
"""
import time
from typing import Any, Dict, Optional

try:
    import requests
except ImportError:
    requests = None

from .logger import get_logger

log = get_logger("http")

RETRYABLE = {429, 500, 502, 503, 504}


def request(
    method: str,
    url: str,
    *,
    headers: Optional[Dict[str, str]] = None,
    json: Optional[Any] = None,
    params: Optional[Dict[str, Any]] = None,
    auth: Optional[tuple] = None,
    data: Optional[Any] = None,
    timeout: int = 30,
    max_retries: int = 3,
) -> "requests.Response":
    """Perform an HTTP request, retrying transient failures."""
    if requests is None:
        raise RuntimeError("`requests` not installed. Run: pip install -r requirements.txt")

    attempt = 0
    while True:
        attempt += 1
        resp = requests.request(
            method, url, headers=headers, json=json,
            params=params, auth=auth, data=data, timeout=timeout,
        )
        if resp.status_code in RETRYABLE and attempt <= max_retries:
            wait = min(2 ** attempt, 30)
            retry_after = resp.headers.get("Retry-After")
            if retry_after and retry_after.isdigit():
                wait = int(retry_after)
            log.warning("HTTP %s on %s -> retry %d/%d in %ss",
                        resp.status_code, url, attempt, max_retries, wait)
            time.sleep(wait)
            continue
        return resp
