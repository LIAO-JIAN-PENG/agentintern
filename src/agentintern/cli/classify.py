from __future__ import annotations

from pathlib import Path

from .. import markers, workflow
from ..alm import get_alm
from ..classify import classify
from ..premises import STAGES
from .audit import repo_stage
from .output import out


def _upsert_classify_comment(alm, task_id: str, body: str) -> None:
    previous = [c for c in alm.get(task_id).comments if c.id and markers.find(markers.CLASSIFY, c)]
    if previous:
        alm.edit_comment(task_id, previous[-1].id, body)
    else:
        alm.comment(task_id, body)


def cmd_classify(a, cfg):
    body = Path(a.file).read_text(encoding="utf-8") if a.file else get_alm(cfg).get(a.task).body
    r = classify(body, repo_stage(cfg, a.stage), cfg["risk"]["high_paths"], paths=a.paths, language=cfg.language)
    out(r.to_json() if a.json else r.to_markdown())
    if a.task and (a.comment or a.label):
        alm = get_alm(cfg)
        if a.comment:
            _upsert_classify_comment(alm, a.task, r.to_markdown())
            workflow.set_risk(alm, cfg.labels, a.task, r.risk)
        if a.label:
            (alm.add_labels if r.verdict == "routine" else alm.remove_labels)(a.task, [cfg.labels["ready"]])
    return 0 if r.verdict == "routine" else 3


def register(sub) -> None:
    s = sub.add_parser("classify", help="pre-dispatch classification: routine / complex (exit 0 = routine, 3 = complex)")
    s.add_argument("task", nargs="?")
    s.add_argument("--file", help="read the spec from a file (no ALM)")
    s.add_argument("--paths", nargs="*", help="override the scope")
    s.add_argument("--stage", choices=STAGES, help="override the repo stage")
    s.add_argument("--json", action="store_true")
    s.add_argument("--comment", action="store_true", help="post the result back to the issue")
    s.add_argument("--label", action="store_true", help="routine → add agent-ready; complex → remove it")
    s.set_defaults(fn=cmd_classify)
