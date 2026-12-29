"""Cross-device cloud snapshot sync client shared by BudgetWise AI desktop & mobile."""

from __future__ import annotations

import json
import os
import secrets
import urllib.error
import urllib.request
from typing import Any, Tuple

DEFAULT_SYNC_API = "https://budgetwise-payment-server.onrender.com"


def generate_sync_key() -> str:
    """Generate a random URL-safe sync key (32 chars) for linking devices."""
    return "BW-" + secrets.token_hex(12).upper()


def _base_url() -> str:
    return os.environ.get("BUDGETWISE_PAYMENT_API", DEFAULT_SYNC_API).rstrip("/")


def normalize_to_canonical(tx_list: list) -> list[dict]:
    """Convert desktop 5-element lists or mobile dicts into canonical transaction dicts."""
    result = []
    for item in tx_list or []:
        if isinstance(item, dict):
            try:
                result.append({
                    "date": str(item.get("date", "")),
                    "description": str(item.get("description", ""))[:200],
                    "category": str(item.get("category", "Food")),
                    "amount": round(float(item.get("amount", 0.0)), 2),
                })
            except (TypeError, ValueError):
                continue
        elif isinstance(item, (list, tuple)) and len(item) >= 5:
            try:
                result.append({
                    "date": str(item[0]),
                    "description": str(item[1])[:200],
                    "category": str(item[2]),
                    "amount": round(float(item[4]), 2),
                })
            except (TypeError, ValueError):
                continue
    return result


def canonical_to_desktop_rows(tx_list: list) -> list[list]:
    """Convert canonical transaction dicts into desktop 5-element row lists."""
    rows = []
    for item in tx_list or []:
        if not isinstance(item, dict):
            continue
        try:
            amt = float(item.get("amount", 0.0))
            cat = str(item.get("category", "Food"))
            formatted = f"+${amt:.2f}" if cat == "Income" else f"-${amt:.2f}"
            rows.append([str(item.get("date", "")), str(item.get("description", ""))[:200], cat, formatted, amt])
        except (TypeError, ValueError):
            continue
    return rows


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
