from __future__ import annotations

import json
from dataclasses import asdict
from datetime import UTC, datetime
from pathlib import Path

from .base import Comment, Source, Task, norm_id


def _now() -> str:
    return datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


class LocalALM:
    name = "local"

    def __init__(self, path: Path, me: str = "local-user", me_source: Source = "member"):
        self.path = path
        self.me = me
        self.me_source: Source = me_source
        self.triggered: list[str] = []
        self.triggered_ci_runs: dict[str, str] = {}
        self.work: dict[str, str] = {}

    def _load(self) -> dict[str, Task]:
        if not self.path.exists():
            return {}
        raw = json.loads(self.path.read_text(encoding="utf-8"))
        out = {}
        for k, v in raw.items():
            v["comments"] = [Comment(**{"source": "member", **c, "id": c.get("id") or str(i)})
                             for i, c in enumerate(v.get("comments", []), 1)]
            out[k] = Task(**v)
        return out

    def _save(self, data: dict[str, Task]) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps({k: asdict(v) for k, v in data.items()}, ensure_ascii=False, indent=2),
                             encoding="utf-8")

    def _mut(self, task_id: str, fn) -> None:
        data = self._load()
        t = data[norm_id(task_id)]
        fn(t)
        t.updated_at = _now()
        self._save(data)

    def get(self, task_id: str) -> Task:
        return self._load()[norm_id(task_id)]

    def opened_by_member(self, task_id: str) -> bool:
        return not self.get(task_id).external_author

    def author_source(self, task_id: str) -> Source:
        return "member" if self.opened_by_member(task_id) else "outsider"

    def open_work(self, task_id: str) -> str:
        return self.work.get(norm_id(task_id), "")

    def reverts(self, since: str) -> dict[str, list[str]]:
        return {k: t.reverted_at for k, t in self._load().items() if t.reverted_at}

    def mark_reverted(self, task_id: str, at: str = "") -> None:
        self._mut(task_id, lambda t: t.reverted_at.append(at or _now()))

    def mark_external(self, task_id: str) -> None:
        self._mut(task_id, lambda t: setattr(t, "external_author", True))

    def list(self, label: str | None = None, state: str = "all", limit: int = 300) -> list[Task]:
        ts = list(self._load().values())
        if label:
            ts = [t for t in ts if label in t.labels]
        if state != "all":
            ts = [t for t in ts if t.state == state]
        return ts[:limit]

    def create(self, title: str, body: str, labels: list[str] | None = None, milestone: str = "") -> Task:
        data = self._load()
        nid = str(max([int(k) for k in data] or [0]) + 1)
        t = Task(id=nid, title=title, body=body, labels=list(labels or []), milestone=milestone, created_at=_now(), updated_at=_now())
        data[nid] = t
        self._save(data)
        return t

    def comment(self, task_id: str, body: str) -> None:
        self._mut(task_id, lambda t: t.comments.append(
            Comment(self.me, body, _now(), str(len(t.comments) + 1), source=self.me_source)))

    def edit_comment(self, task_id: str, comment_id: str, body: str) -> None:
        def f(t: Task):
            for c in t.comments:
                if c.id == comment_id:
                    c.body = body
                    return
            raise KeyError(f"comment {comment_id} not found on task {t.id}")
        self._mut(task_id, f)

    def add_labels(self, task_id: str, labels: list[str]) -> None:
        self._mut(task_id, lambda t: t.labels.extend(x for x in labels if x not in t.labels))

    def remove_labels(self, task_id: str, labels: list[str]) -> None:
        def f(t: Task):
            t.labels = [x for x in t.labels if x not in labels]
        self._mut(task_id, f)

    def current_user(self) -> str:
        return self.me

    def assign(self, task_id: str, login: str) -> None:
        self._mut(task_id, lambda t: t.assignees.append(login) if login not in t.assignees else None)

    def close(self, task_id: str) -> None:
        def f(t: Task):
            t.state, t.closed_at = "closed", _now()
        self._mut(task_id, f)

    def trigger_agent(self, task_id: str, ci_run: str = "") -> None:
        self.triggered.append(norm_id(task_id))
        if ci_run:
            self.triggered_ci_runs[norm_id(task_id)] = ci_run

    def ensure_labels(self, labels: dict[str, str]) -> None:
        return None
