from __future__ import annotations

import json
from functools import partial

from .. import i18n, task, workflow
from ..alm import get_alm
from ..premises import STAGES
from .audit import repo_stage
from .output import err, me, out


def _pull(a, cfg, alm) -> None:
    who = me(alm)
    r = task.pull(alm, cfg, a.task, me=who, base=a.base)
    out(f"✔ {r.dir}\n  worktree: {r.worktree} ({r.branch})\n  copied local files: {', '.join(r.copied) or 'none'}\n"
        f"  past agent reports: {r.reports} → {r.dir / 'history.md'}")
    if not r.assigned:
        err(i18n.t(cfg.language, "task.pull.not_assigned", task=a.task, who=who))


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


def _ci_retry(a, cfg, alm) -> None:
    if not (a.run_url and a.ci_run):
        raise ValueError("ci-retry needs --run-url and --ci-run")
    retried = workflow.retry_after_ci_failure(alm, cfg.labels, a.task, a.run_url, a.ci_run,
                                              cfg["feedback"]["ci_retries"], cfg.language)
    out("✔ agent restarted on the same branch" if retried else "no retry: not in review, or retries used up")


def _local_note(say, local: task.LocalTask) -> str:
    where = say("task.list.worktree", branch=local.branch) if local.worktree else say("task.list.folder_only")
    extras = [say(k) for k, on in (("task.list.dirty", local.dirty), ("task.list.handed_off", local.handed_off)) if on]
    return say("task.list.local", where=" · ".join([where, *extras]))


def _local_json(local: task.LocalTask | None) -> dict | None:
    if local is None:
        return None
    return {"dir": str(local.dir), "worktree": str(local.worktree) if local.worktree else None,
            "branch": local.branch, "dirty": local.dirty, "handed_off": local.handed_off}


def _row_json(row: task.BoardRow) -> dict:
    return {"id": row.id, "title": row.title, "state": row.state, "url": row.remote.url if row.remote else "",
            "labels": row.remote.labels if row.remote else [], "local": _local_json(row.local)}


def _list(a, cfg, alm) -> None:
    rows = task.board(alm, cfg, state=a.state, label=a.label, remote=not a.local, local=not a.remote)
    if a.json:
        out(json.dumps([_row_json(r) for r in rows], ensure_ascii=False, indent=2))
        return
    say = partial(i18n.t, cfg.language)
    if not rows:
        out(say("task.list.empty"))
        return
    for state in workflow.FLOW_STATES:
        group = [r for r in rows if r.state == state]
        if not group:
            continue
        out(f"{say(f'task.state.{state}')} ({len(group)})")
        for r in group:
            note = f"   {_local_note(say, r.local)}" if r.local else ""
            out(f"  #{r.id}  {r.title}{note}")


def _show(a, cfg, alm) -> None:
    say = partial(i18n.t, cfg.language)
    t = alm.get(a.task)
    local = task.local_task(cfg, t.id)
    lines = [f"#{t.id} {t.title}", *([t.url] if t.url else []),
             say(f"task.state.{workflow.flow_state(cfg.labels, t.labels, t.state)}"),
             say("task.show.labels", labels=", ".join(t.labels) or say("common.none")),
             say("task.show.assignees", assignees=", ".join(t.assignees) or say("common.none")),
             say("task.show.comments", count=len(t.comments)),
             say("task.show.local", path=f"{local.dir}   {_local_note(say, local)}") if local
             else say("task.show.not_local"),
             "", t.body]
    out("\n".join(lines))


def _clean(a, cfg, alm) -> int:
    say = partial(i18n.t, cfg.language)
    items = task.clean(alm, cfg, dry_run=a.dry_run, only=a.task or None)
    if not items:
        out(say("task.clean.empty"))
        return
    for i in items:
        if i.action == "skip":
            out(say("task.clean.skipped", task=i.id, reason=say(f"task.clean.reason.{i.reason}")))
        else:
            out(say("task.clean.would_remove" if a.dry_run else "task.clean.removed", task=i.id, title=i.title))
    if all(i.action == "skip" for i in items):
        out(say("task.clean.nothing"))
    return 1 if any(i.reason == "locked" for i in items) else 0


ACTIONS = {"list": _list, "show": _show, "pull": _pull, "dispatch": _dispatch, "done": _done,
           "run-failed": _run_failed, "ci-retry": _ci_retry, "clean": _clean}


def cmd_task(a, cfg):
    if a.action not in ("list", "clean"):
        if len(a.task) != 1:
            raise ValueError(i18n.t(cfg.language, "task.needs_task", action=a.action))
        a.task = a.task[0]
    return ACTIONS[a.action](a, cfg, get_alm(cfg)) or 0


def register(sub) -> None:
    s = sub.add_parser("task", help="human ⇄ agent handoff")
    s.add_argument("action", choices=list(ACTIONS))
    s.add_argument("task", nargs="*", help="issue number (every action except list; clean takes any number of them)")
    s.add_argument("--base", default="main")
    s.add_argument("--stage", choices=STAGES)
    s.add_argument("--dry-run", action="store_true")
    s.add_argument("--no-push-check", action="store_true")
    s.add_argument("--run-url", help="failed workflow run URL (run-failed, ci-retry)")
    s.add_argument("--ci-run", help="id of the failed CI run (ci-retry)")
    s.add_argument("--keep", action="store_true", help="keep the worktree after done")
    s.add_argument("--state", choices=["open", "closed", "all"], default="open", help="remote tasks to list (list)")
    s.add_argument("--label", help="only tasks carrying this label (list)")
    side = s.add_mutually_exclusive_group()
    side.add_argument("--remote", action="store_true", help="only tasks on the ALM, without local state (list)")
    side.add_argument("--local", action="store_true", help="only tasks pulled into the tasks folder (list)")
    s.add_argument("--json", action="store_true", help="machine-readable output (list)")
    s.set_defaults(fn=cmd_task)
