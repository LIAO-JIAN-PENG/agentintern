from __future__ import annotations

from ..config import Config
from .base import ALM, Comment, Task, norm_id
from .github import GitHubALM
from .local import LocalALM

__all__ = ["ALM", "Comment", "GitHubALM", "LocalALM", "Task", "get_alm", "norm_id"]


def get_alm(cfg: Config) -> ALM:
    p = cfg["alm"]["provider"]
    if p == "github":
        return GitHubALM(repo=cfg["alm"].get("repo", ""))
    if p == "local":
        return LocalALM(cfg.root / ".agentflow/local-alm.json")
    raise ValueError(f"unsupported ALM provider: {p} (available: github, local)")
