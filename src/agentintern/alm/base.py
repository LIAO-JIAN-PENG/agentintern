from __future__ import annotations

from dataclasses import dataclass, field
from typing import Literal, Protocol

Source = Literal["member", "workflow", "agent", "outsider"]


@dataclass
class Comment:
    author: str
    body: str
    created_at: str
    id: str = ""
    author_type: str = "User"
    source: Source = "outsider"


@dataclass
class Task:
    id: str
    title: str
    body: str = ""
    labels: list[str] = field(default_factory=list)
    state: Literal["open", "closed"] = "open"
    assignees: list[str] = field(default_factory=list)
    created_at: str = ""
    updated_at: str = ""
    closed_at: str = ""
    url: str = ""
    milestone: str = ""
    external_author: bool = False
    reverted_at: list[str] = field(default_factory=list)
    comments: list[Comment] = field(default_factory=list)


class ALM(Protocol):
    name: str

    def get(self, task_id: str) -> Task: ...
    def opened_by_member(self, task_id: str) -> bool: ...
    def author_source(self, task_id: str) -> Source: ...
    def open_work(self, task_id: str) -> Literal["", "pr", "branch"]: ...
    def reverts(self, since: str) -> dict[str, list[str]]: ...
    def list(self, label: str | None = None, state: str = "all", limit: int = 300) -> list[Task]: ...
    def create(self, title: str, body: str, labels: list[str] | None = None, milestone: str = "") -> Task: ...
    def comment(self, task_id: str, body: str) -> None: ...
    def edit_comment(self, task_id: str, comment_id: str, body: str) -> None: ...
    def add_labels(self, task_id: str, labels: list[str]) -> None: ...
    def remove_labels(self, task_id: str, labels: list[str]) -> None: ...
    def current_user(self) -> str: ...
    def assign(self, task_id: str, login: str) -> None: ...
    def trigger_agent(self, task_id: str, ci_run: str = "") -> None: ...
    def ensure_labels(self, labels: dict[str, str]) -> None: ...


def norm_id(task_id: str) -> str:
    return str(task_id).lstrip("#").removeprefix("WI-").removeprefix("wi-")
