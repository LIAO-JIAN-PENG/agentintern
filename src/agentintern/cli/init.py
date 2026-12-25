from __future__ import annotations

from .. import i18n, scaffold
from .output import err, out


def cmd_init(a, cfg):
    result = scaffold.init(cfg.root, force=a.force)
    for f in result.written:
        out(f"  + {f}")
    for f in result.outside:
        err(i18n.t(cfg.language, "init.outside_root", file=f))
    out("Next: fill in the architecture and build/test commands in CLAUDE.md, then run `agentintern audit`")
    return 1 if result.outside else 0


def register(sub) -> None:
    s = sub.add_parser("init", help="create the minimal setup (config, CLAUDE.md, issue template, .worktreeinclude)")
    s.add_argument("--force", action="store_true")
    s.set_defaults(fn=cmd_init)
