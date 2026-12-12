from __future__ import annotations

import hashlib
import json
from datetime import UTC, datetime
from pathlib import Path

GENESIS = "0" * 64


def _digest(prev: str, entry: dict) -> str:
    payload = json.dumps(entry, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256((prev + payload).encode()).hexdigest()


def _last_hash(path: Path) -> str:
    if not path.exists() or path.stat().st_size == 0:
        return GENESIS
    with path.open("rb") as fh:
        fh.seek(0, 2)
        size = fh.tell()
        fh.seek(max(0, size - 65536))
        tail = fh.read().decode("utf-8", errors="replace").strip().splitlines()
    return json.loads(tail[-1])["hash"] if tail else GENESIS


def append(path: Path, entry: dict) -> dict:
    path.parent.mkdir(parents=True, exist_ok=True)
    body = {"ts": datetime.now(UTC).isoformat(timespec="seconds"), **entry}
    prev = _last_hash(path)
    rec = {**body, "prev": prev, "hash": _digest(prev, body)}
    with path.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
    return rec


def verify(path: Path) -> tuple[bool, int, str]:
    if not path.exists():
        return True, 0, ""
    prev = GENESIS
    n = 0
    for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        rec = json.loads(line)
        h, p = rec.pop("hash"), rec.pop("prev")
        if p != prev:
            return False, n - 1, f"line {n}: prev does not match (a record was deleted or inserted)"
        if _digest(prev, rec) != h:
            return False, n - 1, f"line {n}: content was modified"
        prev = h
    return True, n, ""
