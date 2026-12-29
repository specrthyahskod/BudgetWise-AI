"""GitHub Releases update checker and verified in-app auto-updater for BudgetWise AI."""

from __future__ import annotations

import hashlib
import hmac
import json
import os
import re
import subprocess
import tempfile
import urllib.error
import urllib.request
from typing import Callable, Optional, Tuple

APP_VERSION = "2.2.11"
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


def _find_release_assets(assets: list) -> Tuple[Optional[str], Optional[str], Optional[str]]:
    """Locate the Windows Setup .exe URL, filename, and matching .sha256 URL."""
    exe_url = None
    exe_name = None
    sha_url = None
    for asset in assets or []:
        name = str(asset.get("name") or "")
        url = str(asset.get("browser_download_url") or "")
        if not name or not url.startswith("https://"):
            continue
        low = name.lower()
        if low.startswith("budgetwiseai-setup-") and low.endswith(".exe"):
            exe_url = url
            exe_name = name
        elif low.startswith("budgetwiseai-setup-") and low.endswith(".exe.sha256"):
            sha_url = url
    return exe_url, exe_name, sha_url


def check_for_update(current_version: str = APP_VERSION, timeout: float = 4.0) -> Optional[dict]:
    """Query GitHub Releases and return update metadata if a newer release exists."""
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

    exe_url, exe_name, sha_url = _find_release_assets(payload.get("assets") or [])
    return {
        "latest_version": tag_name.lstrip("v"),
        "tag_name": tag_name,
        "release_url": str(payload.get("html_url") or RELEASES_PAGE_URL),
        "installer_url": exe_url,
        "installer_name": exe_name,
        "checksum_url": sha_url,
    }


def _parse_sha256_text(text: str) -> Optional[str]:
    match = re.search(r"\b([a-fA-F0-9]{64})\b", str(text or ""))
    return match.group(1).lower() if match else None


def verify_file_sha256(filepath: str, expected_hex: str) -> bool:
    """Return True if the file's SHA-256 digest matches expected_hex."""
    if not expected_hex or len(expected_hex) != 64:
        return False
    digest = hashlib.sha256()
    with open(filepath, "rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 256), b""):
            digest.update(chunk)
    return hmac.compare_digest(digest.hexdigest().lower(), expected_hex.lower())


def download_and_verify_update(
    info: dict,
    progress_callback: Optional[Callable[[int], None]] = None,
    timeout: float = 30.0,
) -> str:
    """Download the release installer and verify its SHA-256 checksum.

    Raises RuntimeError if assets are missing or integrity verification fails.
    """
    installer_url = info.get("installer_url")
    checksum_url = info.get("checksum_url")
    installer_name = os.path.basename(str(info.get("installer_name") or "BudgetWiseAI-Setup.exe"))
    if not installer_url or not checksum_url:
        raise RuntimeError("Release is missing the Windows installer or SHA-256 checksum asset.")
    if not (installer_url.startswith("https://") and checksum_url.startswith("https://")):
        raise RuntimeError("Update URLs must use HTTPS.")

    # 1. Fetch expected SHA-256 checksum first.
    sha_req = urllib.request.Request(checksum_url, headers={"User-Agent": f"BudgetWise-AI/{APP_VERSION}"})
    with urllib.request.urlopen(sha_req, timeout=timeout) as resp:
        expected_hash = _parse_sha256_text(resp.read(4096).decode("utf-8", errors="ignore"))
    if not expected_hash:
        raise RuntimeError("Could not parse a valid SHA-256 checksum for this release.")

    # 2. Stream installer into a temp directory.
    update_dir = os.path.join(tempfile.gettempdir(), "BudgetWiseAI-Update")
    os.makedirs(update_dir, exist_ok=True)
    target_path = os.path.join(update_dir, installer_name)
    temp_path = target_path + ".part"

    dl_req = urllib.request.Request(installer_url, headers={"User-Agent": f"BudgetWise-AI/{APP_VERSION}"})
    downloaded = 0
    try:
        with urllib.request.urlopen(dl_req, timeout=timeout) as resp, open(temp_path, "wb") as out:
            total = int(resp.headers.get("Content-Length") or 0)
            while True:
                chunk = resp.read(1024 * 128)
                if not chunk:
                    break
                out.write(chunk)
                downloaded += len(chunk)
                if progress_callback and total > 0:
                    progress_callback(min(99, int((downloaded / total) * 100)))

        # 3. Verify integrity before exposing the installer.
        if not verify_file_sha256(temp_path, expected_hash):
            raise RuntimeError("Downloaded installer failed SHA-256 checksum verification.")

        os.replace(temp_path, target_path)
        if progress_callback:
            progress_callback(100)
        return target_path
    except Exception:
        if os.path.exists(temp_path):
            try:
                os.remove(temp_path)
            except OSError:
                pass
        raise


def launch_silent_installer(installer_path: str) -> None:
    """Start the verified Inno Setup installer in silent upgrade mode."""
    if not os.path.isfile(installer_path):
        raise FileNotFoundError(installer_path)
    subprocess.Popen(
        [installer_path, "/SILENT", "/CLOSEAPPLICATIONS", "/NORESTART"],
        close_fds=True,
    )
