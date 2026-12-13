from __future__ import annotations

from .. import task, workflow
from ..alm import get_alm
from ..premises import STAGES
from .audit import repo_stage
from .output import me, out


def _pull(a, cfg, alm) -> None:
    r = task.pull(alm, cfg, a.task, me=me(), base=a.base)
    out(f"✔ {r.dir}\n  worktree: {r.worktree} ({r.branch})\n  copied local files: {', '.join(r.copied) or 'none'}\n"
        f"  past agent reports: {r.reports} → {r.dir / 'history.md'}")


def _dispatch(a, cfg, alm) -> None:
    items = task.dispatch(alm, cfg, a.task, repo_stage(cfg, a.stage), dry_run=a.dry_run)
    for i in items:
        mark = "🟢 agent-ready" if i.verdict == "routine" else "🟠 left for a human"
        out(f"{mark}  #{i.task_id}  {i.title}" + ("" if i.verdict == "routine" else f"\n      {'; '.join(i.reasons)}"))
    if not items:
        out("plan.md has no \"### subtask\" headings")


def _done(a, cfg, alm) -> None:
    f = task.done(alm, cfg, a.task, check_push=not a.no_push_check, keep_worktree=a.keep)
    out(f"✔ handoff summary: {f}")


def _run_failed(a, cfg, alm) -> None:
    if not a.run_url:
        raise ValueError("run-failed needs --run-url")
    changed = workflow.fail_environment(alm, cfg.labels, a.task, a.run_url, cfg.language)
    out("✔ marked blocked:environment" if changed else "report already delivered; labels unchanged")


ACTIONS = {"pull": _pull, "dispatch": _dispatch, "done": _done, "run-failed": _run_failed}


def cmd_task(a, cfg):
    ACTIONS[a.action](a, cfg, get_alm(cfg))
    return 0


def register(sub) -> None:
    s = sub.add_parser("task", help="human ⇄ agent handoff")
    s.add_argument("action", choices=list(ACTIONS))
    s.add_argument("task")
    s.add_argument("--base", default="main")
    s.add_argument("--stage", choices=STAGES)
    s.add_argument("--dry-run", action="store_true")
    s.add_argument("--no-push-check", action="store_true")
    s.add_argument("--run-url", help="failed workflow run URL (run-failed)")
    s.add_argument("--keep", action="store_true", help="keep the worktree after done")
    s.set_defaults(fn=cmd_task)
