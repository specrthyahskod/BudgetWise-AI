"""BudgetWise .rcd (Record) binary archive format."""

from __future__ import annotations

import gzip
import hashlib
import json
import zlib
from datetime import datetime, timezone


MAGIC_HEADER = b"BWRCD"
CHECKSUM_SIZE = 32
MAX_COMPRESSED_SIZE = 64 * 1024 * 1024
MAX_DECOMPRESSED_SIZE = 32 * 1024 * 1024


class InvalidRCDFileError(Exception):
    """Raised when an .rcd file is corrupt, tampered with, or invalid."""


class RCDFileManager:
    """Pack, save, and unpack BudgetWise weekly financial record archives."""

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
            "period": {
                "start": week_start,
                "end": week_end,
            },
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

    @staticmethod
    def save_file(filepath: str, rcd_bytes: bytes) -> str:
        if not filepath.lower().endswith(".rcd"):
            filepath = f"{filepath}.rcd"

        with open(filepath, "wb") as handle:
            handle.write(rcd_bytes)

        return filepath

    @staticmethod
    def unpack_file(filepath: str) -> dict:
        with open(filepath, "rb") as handle:
            data = handle.read(MAX_COMPRESSED_SIZE + len(MAGIC_HEADER) + CHECKSUM_SIZE + 1)

        min_size = len(MAGIC_HEADER) + CHECKSUM_SIZE
        if len(data) < min_size:
            raise InvalidRCDFileError("File is too small to be a valid .rcd archive.")

        if data[: len(MAGIC_HEADER)] != MAGIC_HEADER:
            raise InvalidRCDFileError("Invalid magic header; not a BudgetWise .rcd file.")

        stored_checksum = data[len(MAGIC_HEADER) : len(MAGIC_HEADER) + CHECKSUM_SIZE]
        compressed = data[len(MAGIC_HEADER) + CHECKSUM_SIZE :]

        computed_checksum = hashlib.sha256(compressed).digest()
        if stored_checksum != computed_checksum:
            raise InvalidRCDFileError("Checksum mismatch; the archive may be incomplete or corrupted.")

        if len(compressed) > MAX_COMPRESSED_SIZE:
            raise InvalidRCDFileError("Archive exceeds the compressed-size limit.")

        try:
            decoder = zlib.decompressobj(16 + zlib.MAX_WBITS)
            json_bytes = decoder.decompress(compressed, MAX_DECOMPRESSED_SIZE + 1)
            if len(json_bytes) > MAX_DECOMPRESSED_SIZE or decoder.unconsumed_tail:
                raise InvalidRCDFileError("Archive exceeds the decompressed-size limit.")
            json_bytes += decoder.flush(MAX_DECOMPRESSED_SIZE + 1 - len(json_bytes))
            if len(json_bytes) > MAX_DECOMPRESSED_SIZE or not decoder.eof or decoder.unused_data:
                raise InvalidRCDFileError("Archive payload is oversized or has trailing data.")
            payload = json.loads(json_bytes.decode("utf-8"))
            if not isinstance(payload, dict) or not isinstance(payload.get("records"), list):
                raise InvalidRCDFileError("Archive payload has an invalid structure.")
            return payload
        except (OSError, zlib.error, json.JSONDecodeError, UnicodeDecodeError) as exc:
            raise InvalidRCDFileError("Unable to decode .rcd payload.") from exc
