"""Lightweight GitHub Releases update checker for BudgetWise AI."""

from __future__ import annotations

import json
import re
import urllib.error
import urllib.request
from typing import Optional, Tuple

APP_VERSION = "2.2.1"
RELEASES_API_URL = "https://api.github.com/repos/specrthyahskod/BudgetWise-AI/releases/latest"
RELEASES_PAGE_URL = "https://github.com/specrthyahskod/BudgetWise-AI/releases/latest"


def _parse_version(version_str: str) -> Optional[Tuple[int, ...]]:
    """Extract a numeric version tuple such as (2, 2, 1) from tags like 'v2.2.1'."""
    match = re.search(r"(\d+)\.(\d+)\.(\d+)", str(version_str or ""))
    if not match:
        return None
    return tuple(int(part) for part in match.groups())


def is_newer_version(latest_tag: str, current_version: str = APP_VERSION) -> bool:
    """Return True if latest_tag represents a strictly newer semantic version."""
    latest = _parse_version(latest_tag)
    current = _parse_version(current_version)
    if latest is None or current is None:
        return False
    return latest > current


def check_for_update(current_version: str = APP_VERSION, timeout: float = 4.0) -> Optional[dict]:
    """Query GitHub Releases and return update info dict if a newer release exists."""
    req = urllib.request.Request(
        RELEASES_API_URL,
        headers={
            "Accept": "application/vnd.github+json",
            "User-Agent": f"BudgetWise-AI/{current_version}",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            if resp.status != 200:
                return None
            payload = json.loads(resp.read().decode("utf-8"))
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, OSError):
        return None

    tag_name = str(payload.get("tag_name") or "").strip()
    if not tag_name or not is_newer_version(tag_name, current_version):
        return None

    return {
        "latest_version": tag_name.lstrip("v"),
        "tag_name": tag_name,
        "release_url": str(payload.get("html_url") or RELEASES_PAGE_URL),
    }
