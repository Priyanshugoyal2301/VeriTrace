"""Tamper-evident audit log: SHA-256 hash-chained JSONL.

Every agent decision is appended as one JSON line. Each entry stores
the hash of the previous entry, so editing, deleting or reordering any
historical entry breaks the chain and verify() reports exactly where.
This is what makes an agent run replayable evidence instead of a claim.
"""

from __future__ import annotations

import hashlib
import json
import threading
from datetime import datetime, timezone
from pathlib import Path

GENESIS = "0" * 64


def _canonical(payload: dict) -> str:
    return json.dumps(payload, sort_keys=True, separators=(",", ":"))


def _entry_hash(prev_hash: str, payload: dict) -> str:
    return hashlib.sha256(f"{prev_hash}:{_canonical(payload)}".encode()).hexdigest()


class AuditLog:
    """Append-only hash-chained log, optionally persisted as JSONL."""

    def __init__(self, path: str | Path | None = None) -> None:
        self.path = Path(path) if path else None
        self._entries: list[dict] = []
        self._lock = threading.Lock()
        if self.path and self.path.exists():
            for line in self.path.read_text(encoding="utf-8").splitlines():
                if line.strip():
                    self._entries.append(json.loads(line))

    def __len__(self) -> int:
        return len(self._entries)

    @property
    def head_hash(self) -> str:
        return self._entries[-1]["hash"] if self._entries else GENESIS

    def append(self, event: str, data: dict) -> dict:
        """Append one decision and return the stored entry (with its hash)."""
        with self._lock:
            payload = {
                "seq": len(self._entries),
                "ts": datetime.now(timezone.utc).isoformat(),
                "event": event,
                "data": data,
            }
            entry = {
                **payload,
                "prev_hash": self.head_hash,
                "hash": _entry_hash(self.head_hash, payload),
            }
            self._entries.append(entry)
            if self.path:
                self.path.parent.mkdir(parents=True, exist_ok=True)
                with self.path.open("a", encoding="utf-8") as fh:
                    fh.write(json.dumps(entry) + "\n")
            return entry

    def verify(self) -> dict:
        """Recompute the whole chain. Any tampering is located by seq."""
        prev = GENESIS
        for entry in self._entries:
            payload = {k: entry[k] for k in ("seq", "ts", "event", "data")}
            if entry["prev_hash"] != prev:
                return {"chain_valid": False, "broken_at_seq": entry["seq"],
                        "reason": "prev_hash mismatch", "entries": len(self._entries)}
            if entry["hash"] != _entry_hash(prev, payload):
                return {"chain_valid": False, "broken_at_seq": entry["seq"],
                        "reason": "hash mismatch (entry was modified)",
                        "entries": len(self._entries)}
            prev = entry["hash"]
        return {"chain_valid": True, "entries": len(self._entries),
                "head_hash": prev}

    def entries(self, event: str | None = None) -> list[dict]:
        if event is None:
            return list(self._entries)
        return [e for e in self._entries if e["event"] == event]
