from __future__ import annotations

from .. import scaffold
from .output import out


def cmd_init(a, cfg):
    for f in scaffold.init(cfg.root, force=a.force):
        out(f"  + {f}")
    out("Next: fill in the architecture and build/test commands in CLAUDE.md, then run `agentintern audit`")
    return 0


def register(sub) -> None:
    s = sub.add_parser("init", help="create the minimal setup (config, CLAUDE.md, issue template, .worktreeinclude)")
    s.add_argument("--force", action="store_true")
    s.set_defaults(fn=cmd_init)
