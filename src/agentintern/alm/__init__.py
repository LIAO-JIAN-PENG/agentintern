from __future__ import annotations

from collections.abc import Callable

from ..config import Config
from .base import ALM, Comment, Task, norm_id
from .github import GitHubALM
from .local import LocalALM

__all__ = ["ALM", "PROVIDERS", "Comment", "GitHubALM", "LocalALM", "Task", "get_alm", "norm_id"]

PROVIDERS: dict[str, Callable[[Config], ALM]] = {
    "github": lambda cfg: GitHubALM(repo=cfg["alm"].get("repo", "")),
    "local": lambda cfg: LocalALM(cfg.root / ".agentintern/local-alm.json"),
}


def get_alm(cfg: Config) -> ALM:
    provider = cfg["alm"]["provider"]
    if provider not in PROVIDERS:
        raise ValueError(f"unsupported ALM provider: {provider} (available: {', '.join(PROVIDERS)})")
    return PROVIDERS[provider](cfg)
