from __future__ import annotations

import tomllib
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

DEFAULTS: dict[str, Any] = {
    "project": {"name": "", "target_stage": "S2", "min_stage": "S0"},
    "alm": {"provider": "github", "repo": "", "agent_login": ""},
    "labels": {
        "ready": "agent-ready",
        "in_progress": "agent:in-progress",
        "review": "agent:review",
        "blocked": "agent:blocked",
        "human": "agent:human-takeover",
        "rejected": "agent:rework",
        "accepted": "agent:accepted",
        "blocked_prefix": "blocked:",
    },
    "risk": {"high_paths": ["**/auth/**", "**/migration*/**", ".github/workflows/**"]},
    "policy": {"deny_bash": [r"git\s+push\s+.*--force"]},
    "paths": {
        "tasks_dir": ".agentintern/tasks",
        "reports_dir": ".agentintern/out",
        "audit_log": ".agentintern/audit/actions.jsonl",
        "eval_dir": "evals",
    },
    "stuck": {"hours": 4},
}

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


def find_root(start: Path | None = None) -> Path:
    cur = (start or Path.cwd()).resolve()
    for p in [cur, *cur.parents]:
        if (p / ".agentintern").is_dir() or (p / ".git").exists():
            return p
    return cur


def load(root: Path | None = None) -> Config:
    root = find_root(root)
    f = root / CONFIG_REL
    if f.exists():
        with f.open("rb") as fh:
            return Config(root=root, data=_merge(DEFAULTS, tomllib.load(fh)), exists=True)
    return Config(root=root, data=_merge(DEFAULTS, {}), exists=False)
