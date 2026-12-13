from __future__ import annotations

import subprocess
from dataclasses import dataclass
from pathlib import Path

from . import i18n
from .alm import ALM, Task
from .classify import acceptance_criteria
from .config import Config
from .markers import ACCEPT, BLOCKED, PULL, REWORK, ROUTINE_CLASSIFY, VERIFY


@dataclass
class Case:
    task: str
    outcome: str
    base: str
    spec: str
    criteria: list[str]
    expected_category: str = ""


def outcome_of(t: Task) -> tuple[str, str]:
    bodies = [c.body for c in t.comments]
    if any(ACCEPT.search(b) for b in bodies):
        return ("rework" if any(REWORK.search(b) for b in bodies) else "accepted"), ""
    reports = [b for b in bodies if BLOCKED.search(b) or VERIFY.search(b)]
    if reports and (m := BLOCKED.search(reports[-1])):
        return "blocked", m.group(1)
    return "", ""


def first_dispatch_time(t: Task) -> str:
    for c in t.comments:
        if ROUTINE_CLASSIFY.search(c.body) or PULL.search(c.body):
            return c.created_at
    return ""


def base_commit(root: Path, before: str) -> str:
    r = subprocess.run(["git", "-C", str(root), "rev-list", "-1", "--first-parent", f"--before={before}", "origin/main"],
                       check=False, capture_output=True, text=True)
    return r.stdout.strip() if r.returncode == 0 else ""


def build(t: Task, root: Path, language: str) -> Case:
    say = lambda key, **p: i18n.t(language, key, **p)  # noqa: E731
    outcome, category = outcome_of(t)
    if not outcome:
        raise RuntimeError(say("eval.not_finished", task=t.id))
    dispatched = first_dispatch_time(t)
    if not dispatched:
        raise RuntimeError(say("eval.no_dispatch", task=t.id))
    base = base_commit(root, dispatched)
    if not base:
        raise RuntimeError(say("eval.no_base", time=dispatched))
    return Case(t.id, outcome, base, t.body, acceptance_criteria(t.body), category)


def render(case: Case, language: str) -> str:
    say = lambda key, **p: i18n.t(language, key, **p)  # noqa: E731
    front = [f'source: "#{case.task}"', f"outcome: {case.outcome}", f"base: {case.base}"]
    if case.expected_category:
        front.append(f"expected_category: {case.expected_category}")
    expected = [f"- {say('eval.expected.criterion', text=c)}" for c in case.criteria]
    if case.expected_category:
        expected.append(f"- {say('eval.expected.category', category=case.expected_category)}")
    return "---\n" + "\n".join(front) + f"\n---\n## Spec\n{case.spec.strip()}\n\n## Expected\n" + "\n".join(expected) + "\n"


def capture(alm: ALM, cfg: Config, task_id: str, force: bool = False) -> tuple[Path, Case]:
    case = build(alm.get(task_id), cfg.root, cfg.language)
    path = cfg.path("eval_dir") / f"{case.task}.md"
    if path.exists() and not force:
        raise RuntimeError(i18n.t(cfg.language, "eval.exists", path=path))
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(render(case, cfg.language), encoding="utf-8")
    return path, case
