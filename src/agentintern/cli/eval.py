from __future__ import annotations

from datetime import UTC, datetime

from .. import evals, i18n
from ..alm import get_alm
from .output import out


def cmd_capture(a, cfg):
    path, case = evals.capture(get_alm(cfg), cfg, a.task, force=a.force)
    out(i18n.t(cfg.language, "eval.captured", task=case.task, path=path, outcome=case.outcome, base=case.base[:12]))
    return 0


def _fmt(value) -> str:
    return "-" if value is None else f"{value:g}"


def cmd_run(a, cfg):
    if not (a.case or a.limit is not None or a.all):
        raise RuntimeError(i18n.t(cfg.language, "eval.run.need_selection"))
    files = evals.select_cases(cfg.path("eval_dir"), a.case or [], None if a.all or a.case else a.limit)
    results = evals.run(cfg, files)
    for r in results:
        verdict = i18n.t(cfg.language, "eval.run.pass" if r.passed else "eval.run.fail")
        stats = i18n.t(cfg.language, "eval.run.stats", duration=_fmt(r.duration_s), cost=_fmt(r.cost_usd))
        out(i18n.t(cfg.language, "eval.run.line", task=r.task, outcome=r.outcome, verdict=verdict, stats=stats,
                   reason=r.reason).rstrip())
    if any(r.check == "not_configured" for r in results):
        out(i18n.t(cfg.language, "eval.run.no_check"))
    if a.record and results:
        path = evals.record(cfg, results, datetime.now(UTC))
        out(i18n.t(cfg.language, "eval.run.recorded", path=path))
    return 0 if all(r.passed for r in results) else 1


def register(sub) -> None:
    s = sub.add_parser("eval", help="regression eval cases").add_subparsers(dest="eval_cmd", required=True)
    c = s.add_parser("capture", help="write evals/<issue>.md from a finished task")
    c.add_argument("task")
    c.add_argument("--force", action="store_true", help="overwrite an existing case")
    c.set_defaults(fn=cmd_capture)
    r = s.add_parser("run", help="re-run cases on their base commit with the agent and compare")
    r.add_argument("--case", action="append", metavar="ISSUE", help="case to run (repeatable)")
    r.add_argument("--limit", type=int, metavar="N", help="run the first N cases")
    r.add_argument("--all", action="store_true", help="run every case")
    r.add_argument("--record", action="store_true", help="also write the verdicts to <eval_dir>/results/ for version control")
    r.set_defaults(fn=cmd_run)
