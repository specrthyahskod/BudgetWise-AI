"""Self-contained cross-device sync client bundled inside the Android/Flet APK."""

from __future__ import annotations

import json
import os
import secrets
import urllib.error
import urllib.request
from typing import Any, Tuple

DEFAULT_SYNC_API = "https://budgetwise-payment-server.onrender.com"

DESKTOP_TO_MOBILE_CATEGORY = {
    "Food": "Dining",
    "Education": "Academic",
    "Transport": "Transport",
    "Shopping": "Groceries",
    "Entertainment": "Entertainment",
    "Income": "Utilities",
}


def generate_sync_key() -> str:
    return "BW-" + secrets.token_hex(12).upper()


def _base_url() -> str:
    return os.environ.get("BUDGETWISE_PAYMENT_API", DEFAULT_SYNC_API).rstrip("/")


def push_sync_snapshot(sync_key: str, payload: dict[str, Any], timeout: float = 10.0) -> Tuple[bool, str]:
    key = str(sync_key or "").strip()
    if len(key) < 16:
        return False, "Sync key must be at least 16 characters."
    body = json.dumps({"sync_key": key, "payload": payload}).encode("utf-8")
    req = urllib.request.Request(
        f"{_base_url()}/api/sync/push",
        data=body,
        method="PUT",
        headers={"Content-Type": "application/json", "Accept": "application/json"},
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            if data.get("status") == "OK":
                return True, f"Synced at {data.get('updated_at', 'just now')}"
            return False, str(data.get("message") or "Sync push failed.")
    except urllib.error.HTTPError as err:
        try:
            return False, str(json.loads(err.read().decode("utf-8")).get("message") or f"HTTP {err.code}")
        except Exception:
            return False, f"Sync push failed (HTTP {err.code})."
    except (urllib.error.URLError, TimeoutError, OSError):
        return False, "Could not reach sync server."


def pull_sync_snapshot(sync_key: str, timeout: float = 10.0) -> Tuple[bool, Any]:
    key = str(sync_key or "").strip()
    if len(key) < 16:
        return False, "Sync key must be at least 16 characters."
    req = urllib.request.Request(
        f"{_base_url()}/api/sync/pull",
        method="GET",
        headers={"Accept": "application/json", "x-sync-key": key},
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            if data.get("status") == "OK":
                return True, data
            return False, str(data.get("message") or "Sync pull failed.")
    except urllib.error.HTTPError as err:
        try:
            return False, str(json.loads(err.read().decode("utf-8")).get("message") or f"HTTP {err.code}")
        except Exception:
            return False, f"Sync pull failed (HTTP {err.code})."
    except (urllib.error.URLError, TimeoutError, OSError):
        return False, "Could not reach sync server."
