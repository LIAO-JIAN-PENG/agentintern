from __future__ import annotations

from pathlib import Path
from typing import NamedTuple

from .config import LOCKFILE_PATHS

CONFIG = """\
[project]
name = "{name}"
target_stage = "S3"
min_stage = "S1"
language = "en"    # en | zh-TW: reports, ALM comments and agent-written prose

[alm]
provider = "github"
repo = ""
# fill in: the agent's login as GitHub shows it (e.g. "claude[bot]"); while empty, its reports are not counted
agent_login = ""   # dedicated GitHub App / machine user for the agent

[risk]
# lockfiles are listed because adding a dependency changes one
high_paths = [
  "**/auth/**", "**/migration*/**", "**/*.sql", ".github/workflows/**", "helm/**",
  {lockfiles},
]
"""

CLAUDE_MD = """\
# {name}

> The first doc shared by agents and new teammates. Keep it short and correct; a wrong doc is worse than none.

## Architecture

<!-- 3–10 lines: main modules, data flow, layering rules (which layer must not depend on which) -->

## Build

```bash
# e.g. mvn -q -DskipTests package
```

## Test

```bash
# e.g. mvn -q test
```

## Local environment

```bash
scripts/dev-up.sh   # start dependent services and seed data in one command
```

## Conventions

- Branch: `agent/<issue>-<slug>` based on `main`, one PR per issue; commit messages reference the issue (`#12`)
- When unsure: stop and file a blocked report instead of guessing

## Do not touch

<!-- high-risk paths: auth, migrations, CI/Helm … (keep in sync with risk.high_paths in .agentintern/config.toml) -->
"""

WORKTREEINCLUDE = """\
# local files (not in git) to copy from the main checkout into each new worktree
.env
.env.local
"""

ISSUE_TEMPLATE = """\
name: Agent task
description: A task that can be dispatched to an agent (must have automatically verifiable acceptance criteria)
labels: []
body:
  - type: textarea
    id: goal
    attributes:
      label: Goal
      description: One or two sentences on the problem and why it matters
    validations:
      required: true
  - type: input
    id: caused-by
    attributes:
      label: Caused by
      description: "Bug fixes only: the task issue whose change caused the bug (or write `Caused by: #<n>` on its own line)"
      placeholder: "#12"
    validations:
      required: false
  - type: textarea
    id: acceptance
    attributes:
      label: Acceptance criteria
      description: A list; each item must be verifiable by a test, screenshot or log (avoid "easy to use", "reasonable")
      placeholder: |
        - `agentintern audit --json` output contains a `stage` field
        - a repo without CLAUDE.md is rated S0
    validations:
      required: true
  - type: textarea
    id: scope
    attributes:
      label: Scope
      description: Paths you expect to change (used by classification to judge risk)
      placeholder: |
        - src/agentintern/audit.py
    validations:
      required: false
"""

FILES = {
    ".agentintern/config.toml": CONFIG,
    "CLAUDE.md": CLAUDE_MD,
    ".worktreeinclude": WORKTREEINCLUDE,
    ".github/ISSUE_TEMPLATE/agent-task.yml": ISSUE_TEMPLATE,
}

GITIGNORE_LINES = [
    ".agentintern/tasks/", ".agentintern/out/", ".agentintern/audit/", ".agentintern/local-alm.json",
    ".claude/settings.local.json",
]


class InitResult(NamedTuple):
    written: list[str]
    outside: list[str]


def _inside(root: Path, f: Path) -> bool:
    return f.resolve().is_relative_to(root.resolve())


def init(root: Path, force: bool = False) -> InitResult:
    result = InitResult(written=[], outside=[])
    for rel, tpl in FILES.items():
        f = root / rel
        if f.exists() and not force:
            continue
        if not _inside(root, f):
            result.outside.append(rel)
            continue
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(tpl.format(name=root.name, lockfiles=",\n  ".join(f'"{p}"' for p in LOCKFILE_PATHS)), encoding="utf-8")
        result.written.append(rel)
    gi = root / ".gitignore"
    if not _inside(root, gi):
        result.outside.append(".gitignore")
        return result
    cur = gi.read_text().splitlines() if gi.exists() else []
    add = [ln for ln in GITIGNORE_LINES if ln not in cur]
    if add:
        gi.write_text("\n".join(cur + ["# agentintern", *add]) + "\n")
        result.written.append(".gitignore")
    return result
