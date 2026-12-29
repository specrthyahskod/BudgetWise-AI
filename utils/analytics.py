"""Minimal, privacy-first anonymous launch counter for monthly active user counts.

Sends only a random local install UUID (hashed server-side) and app version.
Never sends usernames, emails, transactions, or financial data.
Set BUDGETWISE_DISABLE_ANALYTICS=1 to opt out.
"""

from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
import uuid

from utils.updater import APP_VERSION

INSTALL_ID_FILE = os.path.join(os.path.expanduser("~"), ".budgetwise_install_id")


def _get_install_id() -> str:
    if os.path.exists(INSTALL_ID_FILE):
        try:
            existing = open(INSTALL_ID_FILE, "r", encoding="utf-8").read().strip()
            if existing and len(existing) <= 64:
                return existing
        except OSError:
            pass
    new_id = str(uuid.uuid4())
    try:
        with open(INSTALL_ID_FILE, "w", encoding="utf-8") as handle:
            handle.write(new_id)
    except OSError:
        pass
    return new_id


def send_anonymous_ping(timeout: float = 3.0) -> bool:
    """Send a one-time-per-launch anonymous heartbeat. Fails silently offline."""
    if os.environ.get("BUDGETWISE_DISABLE_ANALYTICS") == "1":
        return False
    base_url = os.environ.get("BUDGETWISE_PAYMENT_API", "https://budgetwise-payment-server.onrender.com").rstrip("/")
    if not (base_url.startswith("https://") or base_url.startswith("http://localhost") or base_url.startswith("http://127.0.0.1")):
        return False
    payload = json.dumps({
        "install_id": _get_install_id(),
        "app_version": APP_VERSION,
    }).encode("utf-8")
    req = urllib.request.Request(
        f"{base_url}/api/analytics/ping",
        data=payload,
        method="POST",
        headers={"Content-Type": "application/json", "Accept": "application/json"},
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.status == 200
    except (urllib.error.URLError, TimeoutError, OSError):
        return False
