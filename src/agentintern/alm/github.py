from __future__ import annotations

import json
import re
import subprocess
from collections.abc import Callable
from typing import Literal

from .base import Comment, Task, norm_id

Runner = Callable[[list[str], str | None], str]

MEMBER_ASSOCIATIONS = ("OWNER", "MEMBER", "COLLABORATOR")

FIELDS = "number,title,body,labels,state,assignees,createdAt,updatedAt,closedAt,url,milestone"
MERGED_PR_FIELDS = "number,url,body,headRefName,mergeCommit,mergedAt,closingIssuesReferences"
REVERTS_COMMIT = re.compile(r"This reverts commit ([0-9a-f]{7,40})")


def default_runner(args: list[str], stdin: str | None = None) -> str:
    p = subprocess.run(["gh", *args], input=stdin, capture_output=True, text=True, check=False)
    if p.returncode != 0:
        raise RuntimeError(f"gh {' '.join(args)} failed: {p.stderr.strip()}")
    return p.stdout


def _comment_id(url: str) -> str:
    m = re.search(r"#issuecomment-(\d+)$", url)
    return m.group(1) if m else ""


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
        comments=[
            Comment(author=(c.get("author") or {}).get("login", ""), body=c.get("body", ""),
                    created_at=c.get("createdAt", ""), id=_comment_id(c.get("url", "")))
            for c in d.get("comments", []) or []
        ],
    )


class GitHubALM:
    name = "github"

    def __init__(self, repo: str = "", runner: Runner = default_runner):
        self.repo = repo
        self.run = runner

    def _r(self) -> list[str]:
        return ["-R", self.repo] if self.repo else []

    def get(self, task_id: str) -> Task:
        out = self.run(["issue", "view", norm_id(task_id), *self._r(), "--json", FIELDS + ",comments"], None)
        return _task(json.loads(out))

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
        args = ["issue", "list", *self._r(), "--state", state, "--limit", str(limit), "--json", FIELDS + ",comments"]
        if label:
            args += ["--label", label]
        return [_task(d) for d in json.loads(self.run(args, None) or "[]")]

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
