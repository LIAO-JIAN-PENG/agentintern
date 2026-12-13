from __future__ import annotations

from .. import evals, i18n
from ..alm import get_alm
from .output import out


def cmd_capture(a, cfg):
    path, case = evals.capture(get_alm(cfg), cfg, a.task, force=a.force)
    out(i18n.t(cfg.language, "eval.captured", task=case.task, path=path, outcome=case.outcome, base=case.base[:12]))
    return 0


def register(sub) -> None:
    s = sub.add_parser("eval", help="regression eval cases").add_subparsers(dest="eval_cmd", required=True)
    c = s.add_parser("capture", help="write evals/<issue>.md from a finished task")
    c.add_argument("task")
    c.add_argument("--force", action="store_true", help="overwrite an existing case")
    c.set_defaults(fn=cmd_capture)
