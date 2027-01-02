from __future__ import annotations

import copy
import os
import tomllib
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from . import i18n

DEFAULT_EVAL_AGENT_COMMAND = (
    'claude --disallowedTools "Bash(gh:*),Bash(git push:*),Bash(agentintern report post:*)" '
    "-p --permission-mode acceptEdits --model claude-sonnet-5-5 --output-format json"
)

LOCKFILE_PATHS = tuple(f"**/{name}" for name in (
    "package-lock.json", "npm-shrinkwrap.json", "pnpm-lock.yaml", "yarn.lock", "bun.lock", "bun.lockb",
    "uv.lock", "poetry.lock", "Pipfile.lock", "Cargo.lock", "go.sum", "Gemfile.lock", "composer.lock",
))

DEFAULTS: dict[str, Any] = {
    "project": {"name": "", "target_stage": "S2", "min_stage": "S0", "language": i18n.DEFAULT},
    "alm": {"provider": "github", "repo": "", "agent_login": ""},
    "labels": {
        "ready": "agent-ready",
        "in_progress": "agent:in-progress",
        "review": "agent:review",
        "blocked": "agent:blocked",
        "human": "agent:human-takeover",
        "hold": "agent:hold",
        "rejected": "agent:rework",
        "accepted": "agent:accepted",
        "risk_low": "risk:low",
        "risk_medium": "risk:medium",
        "risk_high": "risk:high",
        "blocked_prefix": "blocked:",
    },
    "risk": {"high_paths": ["**/auth/**", "**/migration*/**", ".github/workflows/**", *LOCKFILE_PATHS]},
    "policy": {"deny_bash": [r"git\s+push\s+.*--force"]},
    "paths": {
        "tasks_dir": ".agentintern/tasks",
        "reports_dir": ".agentintern/out",
        "audit_log": ".agentintern/audit/actions.jsonl",
        "eval_dir": "evals",
    },
    "dispatch": {"auto_risk": [], "wip_limit": 2},
    "stuck": {"hours": 4, "evidence_max_hours": 6},
    "feedback": {"ci_retries": 2},
    "eval": {"agent_command": DEFAULT_EVAL_AGENT_COMMAND, "check_command": "", "timeout_minutes": 30},
}

RISK_LEVELS = ("low", "medium", "high")
CONFIG_REL = Path(".agentintern/config.toml")


def _merge(base: dict, over: dict) -> dict:
    out = dict(base)
    for k, v in over.items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = _merge(out[k], v)
        else:
            out[k] = v
    return out


@dataclass
class Config:
    root: Path
    data: dict = field(default_factory=dict)
    exists: bool = False

    def __getitem__(self, key: str) -> dict:
        return self.data[key]

    def path(self, key: str) -> Path:
        return self.root / self.data["paths"][key]

    @property
    def labels(self) -> dict:
        return self.data["labels"]

    @property
    def language(self) -> str:
        return self.data["project"]["language"]


def _validate_dispatch(dispatch: dict) -> None:
    risks = dispatch["auto_risk"]
    if not isinstance(risks, list) or any(r not in RISK_LEVELS for r in risks):
        raise ValueError(f"invalid [dispatch] auto_risk = {risks!r}: expected a subset of {list(RISK_LEVELS)}")
    limit = dispatch["wip_limit"]
    if isinstance(limit, bool) or not isinstance(limit, int) or limit < 1:
        raise ValueError(f"invalid [dispatch] wip_limit = {limit!r}: expected a positive integer")


def _validate_eval(settings: dict) -> None:
    command = settings["check_command"]
    if not isinstance(command, str):
        raise ValueError(f"invalid [eval] check_command = {command!r}: expected a string")


def find_root(start: Path | None = None) -> Path:
    cur = (start or Path.cwd()).resolve()
    for p in [cur, *cur.parents]:
        if (p / ".agentintern").is_dir() or (p / ".git").exists():
            return p
    return cur


def load(root: Path | None = None, language: str | None = None) -> Config:
    root = find_root(root)
    f = root / CONFIG_REL
    exists = f.exists()
    loaded = tomllib.loads(f.read_text(encoding="utf-8")) if exists else {}
    data = _merge(copy.deepcopy(DEFAULTS), loaded)
    _validate_dispatch(data["dispatch"])
    _validate_eval(data["eval"])
    chosen = language or os.environ.get("AGENTINTERN_LANGUAGE") or data["project"]["language"]
    data["project"]["language"] = i18n.normalize(chosen)
    return Config(root=root, data=data, exists=exists)
