from __future__ import annotations

import os
from datetime import datetime, timedelta

from .. import claims
from .output import out

SESSION_ENV = "AGENTINTERN_SESSION"


def _session(a) -> str:
    s = a.session or os.environ.get(SESSION_ENV)
    if not s:
        raise ValueError(f"needs --session or {SESSION_ENV}")
    return s


def cmd_claim(a, cfg):
    c = claims.claim(cfg.root, a.kind, a.number, _session(a), a.purpose, timedelta(minutes=a.ttl))
    until = datetime.fromisoformat(c.expires_at).astimezone().strftime("%H:%M")
    out(f"✔ claimed {c.kind} #{c.number} until {until} (renew by claiming again)")
    return 0


def cmd_release(a, cfg):
    if bool(a.kind) != bool(a.number):
        raise ValueError("release takes both <kind> and <number>, or neither")
    released = claims.release(cfg.root, _session(a), a.kind, a.number)
    out("\n".join(f"✔ released {c.kind} #{c.number}" for c in released) or "nothing to release")
    return 0


def cmd_claims(a, cfg):
    found = claims.active(cfg.root)
    out("\n".join(c.describe() for c in found) or "no active claims")
    return 0


def register(sub) -> None:
    s = sub.add_parser("claim", help="claim a PR or issue so other local sessions skip it")
    s.add_argument("kind", choices=claims.KINDS)
    s.add_argument("number")
    s.add_argument("--session", help=f"session id (default: ${SESSION_ENV})")
    s.add_argument("--purpose", default="", help="what this session is doing with it")
    s.add_argument("--ttl", type=int, default=int(claims.DEFAULT_TTL.total_seconds() // 60),
                   help="minutes until the claim expires unless renewed")
    s.set_defaults(fn=cmd_claim)

    r = sub.add_parser("release", help="release this session's claims (one item, or all of them)")
    r.add_argument("kind", nargs="?", choices=claims.KINDS)
    r.add_argument("number", nargs="?")
    r.add_argument("--session", help=f"session id (default: ${SESSION_ENV})")
    r.set_defaults(fn=cmd_release)

    ls = sub.add_parser("claims", help="list active claims held by local sessions")
    ls.set_defaults(fn=cmd_claims)
