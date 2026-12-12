from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

from . import __version__, audit, audit_log, config, hooks, metrics, reports, scaffold, task
from .alm import get_alm, norm_id
from .classify import classify
from .premises import STAGES, Premise, stage_index

PR_REPORT_BLOCK = re.compile(r"```json\s+(verify|blocked)-report\s*\n(.*?)\n```", re.DOTALL)


def _out(text: str) -> None:
    sys.stdout.write(text if text.endswith("\n") else text + "\n")


def _me() -> str:
    return os.environ.get("AGENTFLOW_ME") or os.environ.get("GITHUB_ACTOR") or os.environ.get("USER", "me")


def cmd_init(a, cfg):
    for f in scaffold.init(cfg.root, force=a.force):
        _out(f"  + {f}")
    _out("Next: fill in the architecture and build/test commands in CLAUDE.md, then run `agentflow audit`")
    return 0


def cmd_audit(a, cfg):
    if a.agent:
        skill = Path(__file__).resolve().parents[2] / "plugin/skills/readiness-audit/SKILL.md"
        prompt = "Audit this repo following the readiness-audit skill. The static check results are below; " \
                 "fill in the parts that need actually running things and judgment:\n\n" \
                 f"{audit.run(cfg).to_json()}"
        if not shutil.which("claude"):
            _out(f"claude CLI not found. Run manually: claude -p '<prompt>', skill at: {skill}")
            return 2
        return subprocess.call(["claude", "-p", prompt, "--allowedTools", "Read,Grep,Glob,Bash(git *)"])
    r = audit.run(cfg, warn_blocks_stage=a.strict)
    _out(r.to_json() if a.json else r.to_markdown())
    if a.min_stage and stage_index(r.stage) < stage_index(a.min_stage):
        sys.stderr.write(f"\n✖ stage {r.stage} is below the required {a.min_stage}\n")
        return 1
    return 0


def _repo_stage(cfg, override: str | None) -> str:
    return override or audit.run(cfg).stage


def cmd_classify(a, cfg):
    if a.file:
        body = Path(a.file).read_text(encoding="utf-8")
    else:
        body = get_alm(cfg).get(a.task).body
    r = classify(body, _repo_stage(cfg, a.stage), cfg["risk"]["high_paths"], paths=a.paths)
    _out(r.to_json() if a.json else r.to_markdown())
    if a.task and (a.comment or a.label):
        alm = get_alm(cfg)
        if a.comment:
            alm.comment(a.task, r.to_markdown())
        if a.label:
            (alm.add_labels if r.verdict == "routine" else alm.remove_labels)(a.task, [cfg.labels["ready"]])
    return 0 if r.verdict == "routine" else 3


def cmd_report(a, cfg):
    if a.action == "extract":
        m = PR_REPORT_BLOCK.search(sys.stdin.read())
        dst = Path(a.files[0]) if a.files else cfg.path("reports_dir") / "pr-report.json"
        dst.parent.mkdir(parents=True, exist_ok=True)
        dst.write_text(m.group(2) if m else "{}", encoding="utf-8")
        if not m:
            sys.stderr.write("✖ the PR description has no ```json verify-report or blocked-report block\n")
            return 1
        a.files = [str(dst)]
        a.action = "validate"
    if a.action == "example":
        _out(json.dumps(reports.BLOCKED_EXAMPLE if a.kind == "blocked" else reports.VERIFY_EXAMPLE,
                        ensure_ascii=False, indent=2))
        return 0
    files = [Path(f) for f in a.files] or reports.find_reports(cfg.path("reports_dir"))
    if not files:
        sys.stderr.write("no report files\n")
        return 1
    rc = 0
    for f in files:
        try:
            data = reports.load(f)
        except reports.ReportError as e:
            rc = 1
            sys.stderr.write(f"✖ {f}\n" + "".join(f"   - {p}\n" for p in e.problems))
            continue
        if a.action == "validate":
            _out(f"✔ {f} ({data['kind']}, {reports.verdict(data)})")
        elif a.action == "render":
            _out(reports.render(data))
        elif a.action == "post":
            tid = a.task or data["task"]
            alm = get_alm(cfg)
            L = cfg.labels
            alm.comment(tid, reports.render(data))
            alm.remove_labels(tid, [L["in_progress"]])
            if data["kind"] == "blocked":
                alm.add_labels(tid, [L["blocked"], f"{L['blocked_prefix']}{data['category']}"])
            else:
                alm.add_labels(tid, [L["review"]])
            _out(f"✔ posted to #{norm_id(tid)}")
    return rc


def cmd_review(a, cfg):
    alm = get_alm(cfg)
    L = cfg.labels
    if a.decision == "accept":
        alm.remove_labels(a.task, [L["review"], L["rejected"]])
        alm.add_labels(a.task, [L["accepted"]])
        alm.comment(a.task, f"✅ Accepted ({_me()})\n<!-- agentflow:accept -->")
    else:
        if not a.reason:
            sys.stderr.write("rework needs a one-line reason (--reason)\n")
            return 1
        alm.remove_labels(a.task, [L["review"]])
        alm.add_labels(a.task, [L["rejected"], L["ready"]])
        alm.comment(a.task, f"↩️ Sent back for rework ({_me()}): {a.reason}\n<!-- agentflow:rework -->")
    return 0


def cmd_task(a, cfg):
    alm = get_alm(cfg)
    if a.action == "pull":
        r = task.pull(alm, cfg, a.task, me=_me(), base=a.base)
        _out(f"✔ {r.dir}\n  worktree: {r.worktree} ({r.branch})\n  copied local files: {', '.join(r.copied) or 'none'}\n"
             f"  past agent reports: {r.reports} → {r.dir / 'history.md'}")
    elif a.action == "dispatch":
        items = task.dispatch(alm, cfg, a.task, _repo_stage(cfg, a.stage), dry_run=a.dry_run)
        for i in items:
            mark = "🟢 agent-ready" if i.verdict == "routine" else "🟠 left for a human"
            _out(f"{mark}  #{i.task_id}  {i.title}" + ("" if i.verdict == "routine" else f"\n      {'; '.join(i.reasons)}"))
        if not items:
            _out("plan.md has no \"### subtask\" headings")
    elif a.action == "done":
        f = task.done(alm, cfg, a.task, check_push=not a.no_push_check, keep_worktree=a.keep)
        _out(f"✔ handoff summary: {f}")
    return 0


def _metrics(a, cfg):
    tasks = get_alm(cfg).list(state="all", limit=a.limit)
    return metrics.compute(tasks, cfg, days=a.days)


def cmd_metrics(a, cfg):
    m = _metrics(a, cfg)
    if a.json:
        _out(json.dumps(m.to_dict(), ensure_ascii=False, indent=2))
    else:
        r = audit.run(cfg)
        _out(metrics.weekly(m, r.stage, cfg["project"]["target_stage"], r.weakest, cfg["project"]["name"] or cfg.root.name))
    return 0


def cmd_stuck(a, cfg):
    alm = get_alm(cfg)
    m = metrics.compute(alm.list(label=cfg.labels["in_progress"], state="open"), cfg, days=3650)
    for tid in m.stuck:
        _out(f"⏳ #{tid} has made no progress for over {cfg['stuck']['hours']} h")
        if a.comment:
            alm.comment(tid, f"⏳ No progress for over {cfg['stuck']['hours']} h. Agent: deliver a verify or blocked report; "
                             "or a human takes over with `agentflow task pull`.\n<!-- agentflow:stuck -->")
    return 0


def cmd_labels(a, cfg):
    L = cfg.labels
    colors = {L["ready"]: "0E8A16", L["in_progress"]: "FBCA04", L["review"]: "1D76DB", L["blocked"]: "D93F0B",
              L["human"]: "5319E7", L["rejected"]: "B60205", L["accepted"]: "0E8A16"}
    colors.update({f"{L['blocked_prefix']}{p.value}": "F9D0C4" for p in Premise})
    get_alm(cfg).ensure_labels(colors)
    _out(f"✔ {len(colors)} labels synced")
    return 0


def cmd_hook(a, cfg):
    return hooks.main(a.event, cfg)


def cmd_log(a, cfg):
    ok, n, err = audit_log.verify(cfg.path("audit_log"))
    _out(f"{'✔' if ok else '✖'} audit log: {n} lines {'intact' if ok else '— ' + err}")
    return 0 if ok else 1


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="agentflow", description="An environment toolkit that gives teams a reason to trust coding agents")
    p.add_argument("--version", action="version", version=f"agentflow {__version__}")
    p.add_argument("-C", dest="root", help="repo root (default: search upward from the current directory)")
    sub = p.add_subparsers(dest="cmd", required=True)

    s = sub.add_parser("init", help="create the minimal setup (config, CLAUDE.md, issue template, .worktreeinclude)")
    s.add_argument("--force", action="store_true")
    s.set_defaults(fn=cmd_init)

    s = sub.add_parser("audit", help="audit the six premises and rate the repo S0–S5")
    s.add_argument("--json", action="store_true")
    s.add_argument("--strict", action="store_true", help="treat ⚠️ as ❌")
    s.add_argument("--min-stage", choices=STAGES, help="exit 1 when below this stage (CI gate)")
    s.add_argument("--agent", action="store_true", help="let Claude Code fill in the judgment calls (needs the claude CLI)")
    s.set_defaults(fn=cmd_audit)

    s = sub.add_parser("classify", help="pre-dispatch classification: routine / complex (exit 0 = routine, 3 = complex)")
    s.add_argument("task", nargs="?")
    s.add_argument("--file", help="read the spec from a file (no ALM)")
    s.add_argument("--paths", nargs="*", help="override the scope")
    s.add_argument("--stage", choices=STAGES, help="override the repo stage")
    s.add_argument("--json", action="store_true")
    s.add_argument("--comment", action="store_true", help="post the result back to the issue")
    s.add_argument("--label", action="store_true", help="routine → add agent-ready; complex → remove it")
    s.set_defaults(fn=cmd_classify)

    s = sub.add_parser("report", help="verify report / blocked report")
    s.add_argument("action", choices=["validate", "render", "post", "example", "extract"])
    s.add_argument("files", nargs="*")
    s.add_argument("--task")
    s.add_argument("--kind", choices=["blocked", "verify"], default="blocked")
    s.set_defaults(fn=cmd_report)

    s = sub.add_parser("review", help="human decision: accept / rework")
    s.add_argument("decision", choices=["accept", "rework"])
    s.add_argument("task")
    s.add_argument("--reason")
    s.set_defaults(fn=cmd_review)

    s = sub.add_parser("task", help="human ⇄ agent handoff")
    s.add_argument("action", choices=["pull", "dispatch", "done"])
    s.add_argument("task")
    s.add_argument("--base", default="main")
    s.add_argument("--stage", choices=STAGES)
    s.add_argument("--dry-run", action="store_true")
    s.add_argument("--no-push-check", action="store_true")
    s.add_argument("--keep", action="store_true", help="keep the worktree after done")
    s.set_defaults(fn=cmd_task)

    for name, fn in (("metrics", cmd_metrics), ("weekly", cmd_metrics)):
        s = sub.add_parser(name, help="metrics / weekly report")
        s.add_argument("--days", type=int, default=7)
        s.add_argument("--limit", type=int, default=300)
        s.add_argument("--json", action="store_true")
        s.set_defaults(fn=fn)

    s = sub.add_parser("stuck", help="find stuck agent tasks")
    s.add_argument("--comment", action="store_true")
    s.set_defaults(fn=cmd_stuck)

    s = sub.add_parser("labels", help="sync labels on the ALM")
    s.add_argument("action", choices=["sync"])
    s.set_defaults(fn=cmd_labels)

    s = sub.add_parser("hook", help="Claude Code hook entry point (stdin JSON)")
    s.add_argument("event", choices=list(hooks.HANDLERS))
    s.set_defaults(fn=cmd_hook)

    s = sub.add_parser("log", help="verify the audit log hash chain")
    s.add_argument("action", choices=["verify"])
    s.set_defaults(fn=cmd_log)
    return p


def main(argv: list[str] | None = None) -> int:
    a = build_parser().parse_args(argv)
    cfg = config.load(Path(a.root) if a.root else None)
    try:
        return a.fn(a, cfg) or 0
    except (RuntimeError, FileNotFoundError, ValueError, KeyError) as e:
        sys.stderr.write(f"✖ {e}\n")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
