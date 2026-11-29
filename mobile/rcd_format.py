"""Small, self-contained .rcd archive writer for the mobile app bundle."""

from __future__ import annotations

import gzip
import hashlib
import json
from datetime import datetime, timezone

MAGIC_HEADER = b"BWRCD"
CHECKSUM_SIZE = 32
MAX_COMPRESSED_SIZE = 64 * 1024 * 1024
MAX_DECOMPRESSED_SIZE = 32 * 1024 * 1024


class RCDFileManager:
    """Create portable weekly archives without importing desktop modules."""

    @staticmethod
    def pack_weekly_data(
        username: str,
        week_start: str,
        week_end: str,
        transactions: list[dict],
        summary_metrics: dict,
    ) -> bytes:
        if not isinstance(username, str) or len(username) > 200:
            raise ValueError("Username must be text with at most 200 characters.")
        if not isinstance(transactions, list) or len(transactions) > 100_000:
            raise ValueError("Archive must contain at most 100,000 records.")

        payload = {
            "spec": "BudgetWise-Weekly-Record",
            "version": "1.0",
            "created_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "user": username,
            "period": {"start": week_start, "end": week_end},
            "summary": summary_metrics,
            "records": transactions,
        }
        json_bytes = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        if len(json_bytes) > MAX_DECOMPRESSED_SIZE:
            raise ValueError("Archive payload exceeds the uncompressed-size limit.")
        compressed = gzip.compress(json_bytes)
        if len(compressed) > MAX_COMPRESSED_SIZE:
            raise ValueError("Archive payload exceeds the compressed-size limit.")
        checksum = hashlib.sha256(compressed).digest()
        return MAGIC_HEADER + checksum + compressed
