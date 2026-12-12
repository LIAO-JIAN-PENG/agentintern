from __future__ import annotations

from .. import audit_log, hooks, workflow
from ..alm import get_alm
from .output import out


def cmd_labels(a, cfg):
    colors = workflow.label_colors(cfg.labels)
    get_alm(cfg).ensure_labels(colors)
    out(f"✔ {len(colors)} labels synced")
    return 0


def cmd_hook(a, cfg):
    return hooks.main(a.event, cfg)


def cmd_language(a, cfg):
    out(cfg.language)
    return 0


def cmd_log(a, cfg):
    ok, n, problem = audit_log.verify(cfg.path("audit_log"))
    out(f"{'✔' if ok else '✖'} audit log: {n} lines {'intact' if ok else '— ' + problem}")
    return 0 if ok else 1


def register(sub) -> None:
    s = sub.add_parser("labels", help="sync labels on the ALM")
    s.add_argument("action", choices=["sync"])
    s.set_defaults(fn=cmd_labels)

    s = sub.add_parser("hook", help="Claude Code hook entry point (stdin JSON)")
    s.add_argument("event", choices=list(hooks.HANDLERS))
    s.set_defaults(fn=cmd_hook)

    s = sub.add_parser("language", help="print the resolved output language (for skills and scripts)")
    s.set_defaults(fn=cmd_language)

    s = sub.add_parser("log", help="verify the audit log hash chain")
    s.add_argument("action", choices=["verify"])
    s.set_defaults(fn=cmd_log)
