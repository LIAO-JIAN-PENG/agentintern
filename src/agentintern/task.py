from __future__ import annotations

import fnmatch
import re
import shutil
import subprocess
from dataclasses import dataclass, field
from functools import partial
from pathlib import Path

from . import i18n, workflow
from .alm import ALM, Task, norm_id
from .classify import classify
from .config import Config
from .markers import AGENT_REPORT, find, marker

SLUG_WORDS = 5


def slug(title: str) -> str:
    return "-".join(re.findall(r"[a-z0-9]+", title.lower())[:SLUG_WORDS])


def branch_for(task_id: str, title: str = "") -> str:
    base, words = f"agent/{norm_id(task_id)}", slug(title)
    return f"{base}-{words}" if words else base


def git(root: Path, *args: str, check: bool = True) -> str:
    p = subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True, check=False)
    if check and p.returncode != 0:
        raise RuntimeError(f"git {' '.join(args)}: {p.stderr.strip()}")
    return p.stdout.strip()


def existing_branch(root: Path, task_id: str) -> str | None:
    base = f"agent/{norm_id(task_id)}"
    local = git(root, "branch", "--list", "--format=%(refname:short)", base, f"{base}-*", check=False).split()
    remote = [ln.split("refs/heads/", 1)[1] for ln in
              git(root, "ls-remote", "--heads", "origin", base, f"{base}-*", check=False).splitlines()
              if "refs/heads/" in ln]
    return next(iter(local + remote), None)


def main_root(root: Path) -> Path:
    common = git(root, "rev-parse", "--path-format=absolute", "--git-common-dir", check=False)
    return Path(common).parent if common else root


def tasks_root(cfg: Config) -> Path:
    return main_root(cfg.root) / cfg.data["paths"]["tasks_dir"]


def task_dir(cfg: Config, task_id: str) -> Path:
    return tasks_root(cfg) / norm_id(task_id)


def copy_worktreeinclude(src_root: Path, dst_root: Path) -> list[str]:
    f = src_root / ".worktreeinclude"
    if not f.exists():
        return []
    pats = [ln.strip() for ln in f.read_text().splitlines() if ln.strip() and not ln.startswith("#")]
    copied = []
    for p in src_root.rglob("*"):
        if not p.is_file() or ".git" in p.parts or ".agentintern" in p.parts:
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
    assigned: bool = True


def pull(alm: ALM, cfg: Config, task_id: str, me: str, base: str = "main") -> PullResult:
    tid = norm_id(task_id)
    t = alm.get(tid)
    d = task_dir(cfg, tid)
    wt = d / "worktree"
    existing = existing_branch(cfg.root, tid)
    br = existing or branch_for(tid, t.title)
    d.mkdir(parents=True, exist_ok=True)

    if not wt.exists():
        if not existing:
            git(cfg.root, "fetch", "origin", base, check=False)
            fresh = git(cfg.root, "rev-parse", "--verify", "--quiet", f"origin/{base}", check=False)
            git(cfg.root, "worktree", "add", "-b", br, str(wt), f"origin/{base}" if fresh else base)
        elif git(cfg.root, "branch", "--list", br, check=False):
            git(cfg.root, "worktree", "add", str(wt), br)
        else:
            git(cfg.root, "fetch", "origin", br)
            git(cfg.root, "worktree", "add", "-b", br, str(wt), f"origin/{br}")
    copied = copy_worktreeinclude(cfg.root, wt)

    prior = [c for c in t.comments if find(AGENT_REPORT, c)]
    say = partial(i18n.t, cfg.language)
    reports = "\n\n---\n\n".join(c.body for c in prior) or say("common.none")
    (d / "history.md").write_text(
        say("task.history", title=t.title, task=tid, url=t.url, body=t.body, reports=reports), encoding="utf-8"
    )
    (d / "CLAUDE.md").write_text(say("task.claude_md", task=tid, title=t.title, branch=br), encoding="utf-8")
    if not (d / "plan.md").exists():
        (d / "plan.md").write_text(say("task.plan", task=tid), encoding="utf-8")

    workflow.take_over(alm, cfg.labels, tid, me, br, cfg.language)
    assigned = me.lower() in (a.lower() for a in alm.get(tid).assignees)
    return PullResult(dir=d, worktree=wt, branch=br, copied=copied, reports=len(prior), assigned=assigned)


SUB_RE = re.compile(r"(?m)^###\s+(?!#)(.+)$")
SECTION_END_RE = re.compile(r"(?m)^##{0,1}\s+(?!#)")


def _promote_subtask_headings(body: str) -> str:
    return re.sub(r"(?m)^####\s+", "## ", body)


def parse_subtasks(plan: str) -> list[tuple[str, str]]:
    heads = list(SUB_RE.finditer(plan))
    out = []
    for i, m in enumerate(heads):
        next_sub = heads[i + 1].start() if i + 1 < len(heads) else len(plan)
        section_end = SECTION_END_RE.search(plan, m.end(), next_sub)
        end = section_end.start() if section_end else next_sub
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
        raise FileNotFoundError(f"{plan_f} does not exist; run `agentintern task pull {tid}` first")
    say = partial(i18n.t, cfg.language)
    milestone = alm.get(tid).milestone
    items = []
    for title, body in parse_subtasks(plan_f.read_text(encoding="utf-8")):
        r = classify(body, repo_stage, cfg["risk"]["high_paths"], language=cfg.language)
        new_id = "-"
        if not dry_run:
            labels = [cfg.labels["ready"]] if r.verdict == "routine" else []
            full = say("task.child_body", body=body, task=tid, classification=r.to_markdown())
            t = alm.create(title, full, labels, milestone=milestone)
            new_id = t.id
            if r.verdict == "routine" and cfg["alm"].get("agent_login"):
                try:
                    alm.assign(new_id, cfg["alm"]["agent_login"])
                except RuntimeError:
                    pass  # why: the agent account may not be a collaborator; the label is the dispatch signal
        items.append(DispatchItem(title, r.verdict, new_id, r.reasons))
    if items and not dry_run:
        lines = [say("task.subtask_line", task=i.task_id, title=i.title,
                     state=say("task.dispatched" if i.verdict == "routine" else "task.left_for_human")) for i in items]
        alm.comment(tid, say("task.subtasks_heading") + "\n\n" + "\n".join(lines) + f"\n{marker('dispatch')}")
    return items


def done(alm: ALM, cfg: Config, task_id: str, check_push: bool = True, keep_worktree: bool = False) -> Path:
    tid = norm_id(task_id)
    d = task_dir(cfg, tid)
    wt = d / "worktree"
    br = git(wt, "branch", "--show-current") if wt.exists() else existing_branch(cfg.root, tid) or branch_for(tid)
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
    none = i18n.t(cfg.language, "common.none")
    summary = i18n.t(cfg.language, "task.handoff", task=tid, branch=br, log=log or none, plan=plan.strip() or none)
    handoff = f"{summary}\n\n{marker('handoff')}\n"
    d.mkdir(parents=True, exist_ok=True)
    (d / "handoff.md").write_text(handoff, encoding="utf-8")
    workflow.hand_back(alm, cfg.labels, tid, handoff)
    if wt.exists() and not keep_worktree:
        git(main_root(cfg.root), "worktree", "remove", str(wt))
    return d / "handoff.md"


@dataclass
class LocalTask:
    dir: Path
    worktree: Path | None = None
    branch: str = ""
    dirty: bool = False
    handed_off: bool = False


@dataclass
class BoardRow:
    id: str
    title: str
    state: str
    remote: Task | None = None
    local: LocalTask | None = None


def local_task(cfg: Config, task_id: str) -> LocalTask | None:
    d = task_dir(cfg, task_id)
    if not d.is_dir():
        return None
    wt = d / "worktree"
    if not wt.exists():
        return LocalTask(dir=d, handed_off=(d / "handoff.md").exists())
    return LocalTask(dir=d, worktree=wt, branch=git(wt, "branch", "--show-current", check=False),
                     dirty=bool(git(wt, "status", "--porcelain", check=False)),
                     handed_off=(d / "handoff.md").exists())


def local_task_ids(cfg: Config) -> list[str]:
    root = tasks_root(cfg)
    return [p.name for p in root.iterdir() if p.is_dir()] if root.is_dir() else []


def _fetch(alm: ALM, task_id: str) -> Task | None:
    try:
        return alm.get(task_id)
    except (KeyError, RuntimeError):
        return None


def _row(cfg: Config, task_id: str, remote: Task | None, local: LocalTask | None) -> BoardRow:
    if remote is None:
        return BoardRow(task_id, "", "missing", None, local)
    return BoardRow(remote.id, remote.title, workflow.flow_state(cfg.labels, remote.labels, remote.state), remote, local)


def _numeric(row: BoardRow) -> tuple[int, str]:
    return (int(row.id), "") if row.id.isdigit() else (0, row.id)


def board(alm: ALM, cfg: Config, state: str = "open", label: str | None = None,
          remote: bool = True, local: bool = True) -> list[BoardRow]:
    remotes = {t.id: t for t in alm.list(label=label, state=state)} if remote else {}
    rows = {tid: _row(cfg, tid, t, local_task(cfg, tid) if local else None) for tid, t in remotes.items()}
    if local:
        for tid in local_task_ids(cfg):
            if tid in rows:
                continue
            found = _fetch(alm, tid)
            if label and (found is None or label not in found.labels):
                continue
            rows[tid] = _row(cfg, tid, found, local_task(cfg, tid))
    return sorted(rows.values(), key=_numeric)


@dataclass
class CleanItem:
    id: str
    title: str
    action: str
    reason: str = ""


def _locked_worktrees(root: Path) -> set[Path]:
    locked, current = set(), None
    for line in git(root, "worktree", "list", "--porcelain", check=False).splitlines():
        if line.startswith("worktree "):
            current = Path(line.removeprefix("worktree ")).resolve()
        elif line.split(" ", 1)[0] == "locked" and current:
            locked.add(current)
    return locked


def _clean_one(alm: ALM, cfg: Config, task_id: str, dry_run: bool) -> CleanItem:
    remote = _fetch(alm, task_id)
    if remote is None:
        return CleanItem(task_id, "", "skip", "missing")
    if remote.state != "closed":
        return CleanItem(task_id, remote.title, "skip", "open")
    local = local_task(cfg, task_id)
    if local.dirty:
        return CleanItem(task_id, remote.title, "skip", "dirty")
    if local.worktree and local.worktree.resolve() in _locked_worktrees(cfg.root):
        return CleanItem(task_id, remote.title, "skip", "locked")
    if not dry_run:
        if local.worktree:
            git(cfg.root, "worktree", "remove", str(local.worktree))
        shutil.rmtree(local.dir)
    return CleanItem(task_id, remote.title, "remove")


def clean(alm: ALM, cfg: Config, dry_run: bool = False, only: list[str] | None = None) -> list[CleanItem]:
    local_ids = set(local_task_ids(cfg))
    if only is None:
        return [_clean_one(alm, cfg, tid, dry_run) for tid in sorted(local_ids)]
    wanted = list(dict.fromkeys(t.lstrip("#") for t in only))
    return [_clean_one(alm, cfg, tid, dry_run) if tid in local_ids else CleanItem(tid, "", "skip", "not_local")
            for tid in wanted]
