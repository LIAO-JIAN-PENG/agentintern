from __future__ import annotations

import fnmatch
import re
import shutil
import subprocess
from dataclasses import dataclass, field
from pathlib import Path

from .alm import ALM, norm_id
from .classify import classify
from .config import Config

MARK_RE = re.compile(r"<!-- agentflow:(blocked|verify|classify)[^>]*-->")


def branch_for(task_id: str) -> str:
    return f"agent/{norm_id(task_id)}"


def git(root: Path, *args: str, check: bool = True) -> str:
    p = subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True, check=False)
    if check and p.returncode != 0:
        raise RuntimeError(f"git {' '.join(args)}: {p.stderr.strip()}")
    return p.stdout.strip()


def task_dir(cfg: Config, task_id: str) -> Path:
    return cfg.path("tasks_dir") / norm_id(task_id)


def copy_worktreeinclude(src_root: Path, dst_root: Path) -> list[str]:
    f = src_root / ".worktreeinclude"
    if not f.exists():
        return []
    pats = [ln.strip() for ln in f.read_text().splitlines() if ln.strip() and not ln.startswith("#")]
    copied = []
    for p in src_root.rglob("*"):
        if not p.is_file() or ".git" in p.parts or ".agentflow" in p.parts:
            continue
        rel = str(p.relative_to(src_root))
        if any(fnmatch.fnmatch(rel, pat) for pat in pats):
            dst = dst_root / rel
            if not dst.exists():
                dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(p, dst)
                copied.append(rel)
    return copied


@dataclass
class PullResult:
    dir: Path
    worktree: Path
    branch: str
    copied: list[str] = field(default_factory=list)
    reports: int = 0


def pull(alm: ALM, cfg: Config, task_id: str, me: str, base: str = "main") -> PullResult:
    tid = norm_id(task_id)
    t = alm.get(tid)
    d = task_dir(cfg, tid)
    wt = d / "worktree"
    br = branch_for(tid)
    d.mkdir(parents=True, exist_ok=True)

    if not wt.exists():
        git(cfg.root, "fetch", "origin", br, check=False)
        has_remote = bool(git(cfg.root, "ls-remote", "--heads", "origin", br, check=False))
        has_local = bool(git(cfg.root, "branch", "--list", br, check=False))
        if has_local:
            git(cfg.root, "worktree", "add", str(wt), br)
        elif has_remote:
            git(cfg.root, "worktree", "add", "-b", br, str(wt), f"origin/{br}")
        else:
            git(cfg.root, "worktree", "add", "-b", br, str(wt), base)
    copied = copy_worktreeinclude(cfg.root, wt)

    prior = [c for c in t.comments if MARK_RE.search(c.body)]
    (d / "history.md").write_text(
        f"# {t.title} (#{tid})\n\n{t.url}\n\n## Spec\n\n{t.body}\n\n## Reports left by the agent\n\n"
        + ("\n\n---\n\n".join(c.body for c in prior) or "(none)"),
        encoding="utf-8",
    )
    (d / "CLAUDE.md").write_text(
        f"# Task #{tid}: {t.title}\n\n"
        f"- Spec and the agent's past reports: @history.md\n- Code is in worktree/ (branch `{br}`)\n"
        f"- Write the plan in plan.md; to split it, use \"### Subtask title\" + \"#### Acceptance criteria\", "
        f"then run `agentflow task dispatch {tid}`\n"
        f"- When finished, run `agentflow task done {tid}`\n",
        encoding="utf-8",
    )
    if not (d / "plan.md").exists():
        (d / "plan.md").write_text(f"# Plan: #{tid}\n\n## Subtasks\n\n", encoding="utf-8")

    L = cfg.labels
    alm.remove_labels(tid, [L["in_progress"], L["blocked"], L["ready"]])
    alm.add_labels(tid, [L["human"]])
    alm.assign(tid, me)
    alm.comment(tid, f"🙋 {me} took this over manually (`agentflow task pull`), branch `{br}`.\n<!-- agentflow:pull -->")
    return PullResult(dir=d, worktree=wt, branch=br, copied=copied, reports=len(prior))


SUB_RE = re.compile(r"(?m)^###\s+(?!#)(.+)$")


def _promote_subtask_headings(body: str) -> str:
    return re.sub(r"(?m)^####\s+", "## ", body)


def parse_subtasks(plan: str) -> list[tuple[str, str]]:
    heads = list(SUB_RE.finditer(plan))
    out = []
    for i, m in enumerate(heads):
        end = heads[i + 1].start() if i + 1 < len(heads) else len(plan)
        body = plan[m.end():end].strip()
        body = _promote_subtask_headings(body)
        out.append((m.group(1).strip(), body))
    return out


@dataclass
class DispatchItem:
    title: str
    verdict: str
    task_id: str
    reasons: list[str]


def dispatch(alm: ALM, cfg: Config, task_id: str, repo_stage: str, dry_run: bool = False) -> list[DispatchItem]:
    tid = norm_id(task_id)
    plan_f = task_dir(cfg, tid) / "plan.md"
    if not plan_f.exists():
        raise FileNotFoundError(f"{plan_f} does not exist; run `agentflow task pull {tid}` first")
    items = []
    for title, body in parse_subtasks(plan_f.read_text(encoding="utf-8")):
        r = classify(body, repo_stage, cfg["risk"]["high_paths"])
        new_id = "-"
        if not dry_run:
            labels = [cfg.labels["ready"]] if r.verdict == "routine" else []
            full = f"{body}\n\n---\nParent: #{tid}\n\n<details><summary>Classification</summary>\n\n{r.to_markdown()}\n</details>"
            t = alm.create(title, full, labels)
            new_id = t.id
            if r.verdict == "routine" and cfg["alm"].get("agent_login"):
                try:
                    alm.assign(new_id, cfg["alm"]["agent_login"])
                except RuntimeError:
                    pass  # why: the agent account may not be a collaborator; the label is the dispatch signal
        items.append(DispatchItem(title, r.verdict, new_id, r.reasons))
    if items and not dry_run:
        lines = [f"- [ ] #{i.task_id} {i.title} — {'🟢 dispatched to agent' if i.verdict == 'routine' else '🟠 left for a human'}"
                 for i in items]
        alm.comment(tid, "## Subtasks\n\n" + "\n".join(lines) + "\n<!-- agentflow:dispatch -->")
    return items


def done(alm: ALM, cfg: Config, task_id: str, check_push: bool = True, keep_worktree: bool = False) -> Path:
    tid = norm_id(task_id)
    d = task_dir(cfg, tid)
    wt = d / "worktree"
    br = branch_for(tid)
    log = ""
    if wt.exists():
        if git(wt, "status", "--porcelain"):
            raise RuntimeError("the worktree has uncommitted changes")
        if check_push:
            ahead = git(wt, "rev-list", "--count", f"origin/{br}..HEAD", check=False)
            if ahead != "0":
                raise RuntimeError(f"branch {br} is not pushed (or missing on the remote); use --no-push-check to skip")
        log = git(wt, "log", "--oneline", "-n", "20", check=False)
    plan = (d / "plan.md").read_text(encoding="utf-8") if (d / "plan.md").exists() else ""
    handoff = (
        f"## 🤝 Handoff summary | #{tid}\n\n**Branch** `{br}`\n\n**Commits**\n```\n{log or '(none)'}\n```\n\n"
        f"**Plan**\n\n{plan.strip() or '(none)'}\n\n<!-- agentflow:handoff -->\n"
    )
    d.mkdir(parents=True, exist_ok=True)
    (d / "handoff.md").write_text(handoff, encoding="utf-8")
    alm.comment(tid, handoff)
    L = cfg.labels
    alm.remove_labels(tid, [L["human"]])
    alm.add_labels(tid, [L["review"]])
    if wt.exists() and not keep_worktree:
        git(cfg.root, "worktree", "remove", str(wt))
    return d / "handoff.md"
