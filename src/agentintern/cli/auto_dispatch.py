from __future__ import annotations

from .. import autodispatch, i18n
from ..alm import get_alm
from .audit import repo_stage
from .output import out


def cmd_auto_dispatch(a, cfg):
    say = lambda key, **kw: i18n.t(cfg.language, key, **kw)  # noqa: E731
    if not cfg["dispatch"]["auto_risk"]:
        out(say("auto_dispatch.off"))
        return 0
    result = autodispatch.dispatch(get_alm(cfg), cfg, repo_stage(cfg, None), dry_run=a.dry_run)
    for task_id, title, _ in result.picks:
        out(say("auto_dispatch.would" if a.dry_run else "auto_dispatch.done", id=task_id, title=title))
    for f in result.failed:
        out(say("auto_dispatch.failed", id=f.task_id, title=f.title, error=f.error))
    for s in result.skipped:
        out(say("auto_dispatch.skipped", id=s.task_id, title=s.title, reason=say(s.reason_key, **s.params)))
    if not result.picks and not result.skipped and not result.failed:
        out(say("auto_dispatch.none"))
    return 0


def register(sub) -> None:
    s = sub.add_parser("auto-dispatch", help="dispatch routine issues within [dispatch] auto_risk to the remote agent")
    s.add_argument("--dry-run", action="store_true", help="list what would be dispatched and why others are skipped")
    s.set_defaults(fn=cmd_auto_dispatch)
