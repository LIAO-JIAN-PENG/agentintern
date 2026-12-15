from __future__ import annotations

from .. import workflow
from ..alm import get_alm
from .output import me


def cmd_review(a, cfg):
    alm = get_alm(cfg)
    if a.decision == "accept":
        workflow.accept(alm, cfg.labels, a.task, me(alm), cfg.language)
    else:
        workflow.rework(alm, cfg.labels, a.task, me(alm), a.reason, cfg.language)
    return 0


def register(sub) -> None:
    s = sub.add_parser("review", help="human decision: accept / rework")
    s.add_argument("decision", choices=["accept", "rework"])
    s.add_argument("task")
    s.add_argument("--reason")
    s.set_defaults(fn=cmd_review)
