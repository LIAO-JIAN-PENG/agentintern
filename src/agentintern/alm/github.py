from __future__ import annotations

import json
import re
import subprocess
from collections.abc import Callable
from typing import Literal

from .base import Comment, Source, Task, norm_id

Runner = Callable[[list[str], str | None], str]

MEMBER_ASSOCIATIONS = ("OWNER", "MEMBER", "COLLABORATOR")
WORKFLOW_LOGIN = "github-actions[bot]"

FIELDS = "number,title,body,labels,state,assignees,createdAt,updatedAt,closedAt,url,milestone"
MERGED_PR_FIELDS = "number,url,body,headRefName,mergeCommit,mergedAt,closingIssuesReferences"
REVERTS_COMMIT = re.compile(r"This reverts commit ([0-9a-f]{7,40})")


def default_runner(args: list[str], stdin: str | None = None) -> str:
    p = subprocess.run(["gh", *args], input=stdin, capture_output=True, text=True, check=False)
    if p.returncode != 0:
        raise RuntimeError(f"gh {' '.join(args)} failed: {p.stderr.strip()}")
    return p.stdout


def _tasks_of(pr: dict) -> list[str]:
    closed = [str(i["number"]) for i in pr.get("closingIssuesReferences") or []]
    branch = re.match(r"agent/(\d+)(?:-|$)", pr.get("headRefName") or "")
    return closed or ([branch.group(1)] if branch else [])


def _reverted_pr_numbers(pr: dict) -> list[int]:
    repo = pr["url"].split("/pull/")[0].split("/", 3)[-1]
    return [int(n) for n in re.findall(rf"(?im)^Reverts (?:{re.escape(repo)})?#(\d+)", pr.get("body") or "")]


def _task(d: dict) -> Task:
    return Task(
        id=str(d["number"]),
        title=d.get("title", ""),
        body=d.get("body") or "",
        labels=[x["name"] for x in d.get("labels", [])],
        state=(d.get("state") or "open").lower(),
        assignees=[x["login"] for x in d.get("assignees", [])],
        created_at=d.get("createdAt") or "",
        updated_at=d.get("updatedAt") or "",
        closed_at=d.get("closedAt") or "",
        url=d.get("url", ""),
        milestone=(d.get("milestone") or {}).get("title", ""),
    )


class GitHubALM:
    name = "github"

    def __init__(self, repo: str = "", runner: Runner = default_runner, agent_login: str = ""):
        self.repo = repo
        self.run = runner
        self.agent_login = agent_login

    def _source(self, user: dict, association: str) -> Source:
        login = user.get("login", "")
        if self.agent_login and login == self.agent_login and login != WORKFLOW_LOGIN:
            return "agent"
        if user.get("type") != "Bot":
            return "member" if association in MEMBER_ASSOCIATIONS else "outsider"
        name = login.removesuffix("[bot]")
        if name == WORKFLOW_LOGIN.removesuffix("[bot]"):
            return "workflow"
        agent = self.agent_login.removeprefix("app/").removesuffix("[bot]")
        return "agent" if name == agent else "outsider"

    def _comments(self, path: str) -> list[tuple[str, Comment]]:
        out = self.run(["api", "--paginate", path, "-q", ".[] | @json"], None)
        found = []
        for line in filter(None, out.split("\n")):
            c = json.loads(line)
            user = c.get("user") or {}
            comment = Comment(author=user.get("login", ""), body=c.get("body") or "",
                              created_at=c.get("created_at", ""), id=str(c.get("id", "")),
                              source=self._source(user, c.get("author_association", "")))
            found.append((c.get("issue_url", "").rsplit("/", 1)[-1], comment))
        return found

    def _r(self) -> list[str]:
        return ["-R", self.repo] if self.repo else []

    def get(self, task_id: str) -> Task:
        out = self.run(["issue", "view", norm_id(task_id), *self._r(), "--json", FIELDS], None)
        task = _task(json.loads(out))
        repo = self.repo or "{owner}/{repo}"
        path = f"repos/{repo}/issues/{norm_id(task_id)}/comments?per_page=100"
        task.comments = [c for _, c in self._comments(path)]
        return task

    def author_source(self, task_id: str) -> Source:
        repo = self.repo or "{owner}/{repo}"
        issue = json.loads(self.run(["api", f"repos/{repo}/issues/{norm_id(task_id)}"], None))
        return self._source(issue.get("user") or {}, issue.get("author_association", ""))

    def opened_by_member(self, task_id: str) -> bool:
        repo = self.repo or "{owner}/{repo}"
        out = self.run(["api", f"repos/{repo}/issues/{norm_id(task_id)}", "-q", ".author_association"], None)
        return out.strip() in MEMBER_ASSOCIATIONS

    def open_work(self, task_id: str) -> Literal["", "pr", "branch"]:
        prefix = f"agent/{norm_id(task_id)}-"
        prs = json.loads(self.run(["pr", "list", *self._r(), "--state", "open", "--json", "headRefName"], None) or "[]")
        if any(p["headRefName"].startswith(prefix) for p in prs):
            return "pr"
        repo = self.repo or "{owner}/{repo}"
        refs = self.run(["api", f"repos/{repo}/git/matching-refs/heads/{prefix}", "-q", ".[].ref"], None)
        return "branch" if any(self._ahead_of_main(repo, ref) for ref in refs.split()) else ""

    def reverts(self, since: str) -> dict[str, list[str]]:
        repo = self.repo or "{owner}/{repo}"
        default = self.run(["api", f"repos/{repo}", "-q", ".default_branch"], None).strip()
        out = self.run(["pr", "list", *self._r(), "--state", "merged", "--base", default, "--limit", "1000",
                        "--json", MERGED_PR_FIELDS], None)
        prs = {p["number"]: p for p in json.loads(out or "[]")}
        log = self.run(["api", "--paginate", f"repos/{repo}/commits?since={since}&per_page=100",
                        "--jq", ".[].commit | [.committer.date, .message] | @json"], None)
        undone = [(p["mergedAt"], prs[n]) for p in prs.values() for n in _reverted_pr_numbers(p) if n in prs]
        for line in filter(None, log.split("\n")):
            at, message = json.loads(line)
            undone += [(at, p) for sha in REVERTS_COMMIT.findall(message) for p in prs.values()
                       if (p.get("mergeCommit") or {}).get("oid", "").startswith(sha)]
        reverted: dict[str, list[str]] = {}
        for at, original in undone:
            for tid in _tasks_of(original):
                reverted.setdefault(tid, []).append(at)
        return reverted

    def _ahead_of_main(self, repo: str, ref: str) -> bool:
        branch = ref.removeprefix("refs/heads/")
        out = self.run(["api", f"repos/{repo}/compare/main...{branch}", "-q", ".ahead_by"], None)
        return out.strip() != "0"

    def list(self, label: str | None = None, state: str = "all", limit: int = 300) -> list[Task]:
        args = ["issue", "list", *self._r(), "--state", state, "--limit", str(limit), "--json", FIELDS]
        if label:
            args += ["--label", label]
        tasks = [_task(d) for d in json.loads(self.run(args, None) or "[]")]
        if tasks:
            self._attach_comments(tasks)
        return tasks

    def _attach_comments(self, tasks: list[Task]) -> None:
        repo = self.repo or "{owner}/{repo}"
        path = f"repos/{repo}/issues/comments?per_page=100"
        if oldest := min(t.created_at for t in tasks):
            path += f"&since={oldest}"
        by_id = {t.id: t for t in tasks}
        for issue_id, comment in self._comments(path):
            if issue_id in by_id:
                by_id[issue_id].comments.append(comment)

    def create(self, title: str, body: str, labels: list[str] | None = None, milestone: str = "") -> Task:
        args = ["issue", "create", *self._r(), "--title", title, "--body-file", "-"]
        for lb in labels or []:
            args += ["--label", lb]
        if milestone:
            args += ["--milestone", milestone]
        url = self.run(args, body).strip().splitlines()[-1]
        m = re.search(r"/issues/(\d+)", url)
        return Task(id=m.group(1) if m else url, title=title, body=body, labels=labels or [], milestone=milestone, url=url)

    def comment(self, task_id: str, body: str) -> None:
        self.run(["issue", "comment", norm_id(task_id), *self._r(), "--body-file", "-"], body)

    def edit_comment(self, task_id: str, comment_id: str, body: str) -> None:
        repo = self.repo or "{owner}/{repo}"
        self.run(["api", "-X", "PATCH", f"repos/{repo}/issues/comments/{comment_id}", "--input", "-"],
                 json.dumps({"body": body}))

    def add_labels(self, task_id: str, labels: list[str]) -> None:
        if labels:
            self.run(["issue", "edit", norm_id(task_id), *self._r(), "--add-label", ",".join(labels)], None)

    def remove_labels(self, task_id: str, labels: list[str]) -> None:
        if labels:
            self.run(["issue", "edit", norm_id(task_id), *self._r(), "--remove-label", ",".join(labels)], None)

    def current_user(self) -> str:
        return self.run(["api", "user", "--jq", ".login"], None).strip()

    def assign(self, task_id: str, login: str) -> None:
        self.run(["issue", "edit", norm_id(task_id), *self._r(), "--add-assignee", login], None)

    def trigger_agent(self, task_id: str, ci_run: str = "") -> None:
        args = ["workflow", "run", "agent.yml", *self._r(), "-f", f"issue={norm_id(task_id)}"]
        if ci_run:
            args += ["-f", f"ci_run={ci_run}"]
        self.run(args, None)

    def ensure_labels(self, labels: dict[str, str]) -> None:
        for name, color in labels.items():
            self.run(["label", "create", name, *self._r(), "--color", color, "--force"], None)
