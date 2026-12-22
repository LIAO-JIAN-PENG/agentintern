from __future__ import annotations

import json

from .. import audit, metrics, workflow
from ..alm import get_alm
from .output import out


def cmd_metrics(a, cfg):
    alm = get_alm(cfg)
    m = metrics.compute(alm.list(state="all", limit=a.limit), cfg, days=a.days, reverts=alm.reverts,
                        author_source=alm.author_source)
    if a.json:
        out(json.dumps(m.to_dict(), ensure_ascii=False, indent=2))
    else:
        r = audit.run(cfg)
        project = cfg["project"]["name"] or cfg.root.name
        out(metrics.weekly(m, r.stage, cfg["project"]["target_stage"], r.weakest, project, language=cfg.language))
    return 0


def cmd_stuck(a, cfg):
    alm = get_alm(cfg)
    hours = cfg["stuck"]["hours"]
    m = metrics.compute(alm.list(label=cfg.labels["in_progress"], state="open"), cfg, days=3650)
    for tid in m.stuck:
        out(f"⏳ #{tid} has made no progress for over {hours} h")
        if a.comment:
            workflow.flag_stuck(alm, tid, hours, cfg.language)
    return 0


def register(sub) -> None:
    for name in ("metrics", "weekly"):
        s = sub.add_parser(name, help="metrics / weekly report")
        s.add_argument("--days", type=int, default=7)
        s.add_argument("--limit", type=int, default=300)
        s.add_argument("--json", action="store_true")
        s.set_defaults(fn=cmd_metrics)

    s = sub.add_parser("stuck", help="find stuck agent tasks")
    s.add_argument("--comment", action="store_true")
    s.set_defaults(fn=cmd_stuck)
