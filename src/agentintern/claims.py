from __future__ import annotations

import fcntl
import json
import os
import re
import subprocess
from contextlib import contextmanager
from dataclasses import asdict, dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path

from .alm import norm_id

KINDS = ("pr", "issue")
DEFAULT_TTL = timedelta(minutes=30)
SAFE_ID = re.compile(r"[\w.-]+")


@dataclass(frozen=True)
class Claim:
    kind: str
    number: str
    session: str
    purpose: str
    acquired_at: str
    expires_at: str

    @property
    def key(self) -> str:
        return f"{self.kind}-{self.number}"

    def expired(self, now: datetime) -> bool:
        return datetime.fromisoformat(self.expires_at) <= now

    def describe(self) -> str:
        since = datetime.fromisoformat(self.acquired_at).astimezone().strftime("%Y-%m-%d %H:%M")
        purpose = f" ({self.purpose})" if self.purpose else ""
        return f"{self.kind} #{self.number} held by session {self.session}{purpose} since {since}"


class ClaimHeld(RuntimeError):
    def __init__(self, claim: Claim):
        super().__init__(claim.describe())
        self.claim = claim


def claims_dir(root: Path) -> Path:
    p = subprocess.run(["git", "-C", str(root), "rev-parse", "--git-common-dir"],
                       capture_output=True, text=True, check=False)
    if p.returncode != 0:
        raise RuntimeError(f"not a git repository: {root}")
    return (root / p.stdout.strip()).resolve() / "agentintern" / "claims"


def _now() -> datetime:
    return datetime.now(UTC)


def _key(kind: str, number: str) -> tuple[str, str]:
    if kind not in KINDS:
        raise ValueError(f"kind must be one of {', '.join(KINDS)}: {kind}")
    n = norm_id(number)
    if not SAFE_ID.fullmatch(n):
        raise ValueError(f"invalid number: {number}")
    return kind, n


@contextmanager
def _locked(root: Path):
    d = claims_dir(root)
    d.mkdir(parents=True, exist_ok=True)
    with open(d / ".lock", "w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        yield d


def _read(path: Path) -> Claim | None:
    try:
        return Claim(**json.loads(path.read_text(encoding="utf-8")))
    except (FileNotFoundError, json.JSONDecodeError, TypeError):
        return None


def _write(d: Path, c: Claim) -> None:
    tmp = d / f".{c.key}.tmp"
    tmp.write_text(json.dumps(asdict(c), ensure_ascii=False), encoding="utf-8")
    os.replace(tmp, d / f"{c.key}.json")


def claim(root: Path, kind: str, number: str, session: str, purpose: str = "",
          ttl: timedelta = DEFAULT_TTL, now: datetime | None = None) -> Claim:
    kind, number = _key(kind, number)
    now = now or _now()
    with _locked(root) as d:
        held = _read(d / f"{kind}-{number}.json")
        if held and held.session != session and not held.expired(now):
            raise ClaimHeld(held)
        renewing = held and held.session == session and not held.expired(now)
        c = Claim(kind, number, session, purpose or (held.purpose if renewing else ""),
                  held.acquired_at if renewing else now.isoformat(), (now + ttl).isoformat())
        _write(d, c)
        return c


def release(root: Path, session: str, kind: str | None = None, number: str | None = None,
            now: datetime | None = None) -> list[Claim]:
    target = _key(kind, number) if kind else None
    now = now or _now()
    released = []
    with _locked(root) as d:
        for path in sorted(d.glob("*.json")):
            c = _read(path)
            if c is None or (target and (c.kind, c.number) != target):
                continue
            if c.session != session:
                if target and not c.expired(now):
                    raise ClaimHeld(c)
                continue
            path.unlink()
            released.append(c)
    return released


def active(root: Path, now: datetime | None = None) -> list[Claim]:
    now = now or _now()
    with _locked(root) as d:
        found = [_read(p) for p in sorted(d.glob("*.json"))]
    return [c for c in found if c and not c.expired(now)]
