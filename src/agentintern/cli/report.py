from __future__ import annotations

import json
import os
import sys
from pathlib import Path

from .. import evals, i18n, opinion, reports, workflow
from ..alm import get_alm, norm_id
from .output import err, out


def _extract(a, cfg) -> int:
    body = sys.stdin.read()
    issue = reports.issue_of_branch(a.branch or "")
    if issue and not reports.closes_issue(body, issue):
        err(f"✖ the PR description lacks `Closes #{issue}` (Fixes/Resolves also work); without it the issue stays open after merge")
        return 1
    found = reports.extract_from_pr(body)
    dst = Path(a.files[0]) if a.files else cfg.path("reports_dir") / "pr-report.json"
    dst.parent.mkdir(parents=True, exist_ok=True)
    dst.write_text(found or "{}", encoding="utf-8")
    if found is None:
        err("✖ the PR description has no ```json verify-report or blocked-report block")
        return 1
    a.files = [str(dst)]
    a.action = "validate"
    return 0


def _env_run_url() -> str:
    server, repo, run = (os.environ.get(k, "") for k in ("GITHUB_SERVER_URL", "GITHUB_REPOSITORY", "GITHUB_RUN_ID"))
    return f"{server}/{repo}/actions/runs/{run}" if server and repo and run else ""


def _handle(a, cfg, f: Path, data: dict) -> None:
    if a.action == "validate":
        out(f"✔ {f} ({data['kind']}, {reports.verdict(data)})")
    elif a.action == "render":
        out(reports.render(data, cfg.language))
    elif a.action == "post":
        tid = workflow.post_report(get_alm(cfg), cfg.labels, a.task or data["task"], data, cfg.language,
                                   a.run_url or _env_run_url())
        out(f"✔ posted to #{tid}")


def _draft(a, cfg) -> int:
    if not a.task:
        err("✖ report draft needs --task")
        return 1
    tid = norm_id(a.task)
    junit = Path(a.junit).read_text(encoding="utf-8") if a.junit else None
    data = reports.draft(tid, get_alm(cfg).get(tid).body, reports.git_numstat(cfg.root, a.base),
                         cfg["risk"]["high_paths"], junit, cfg.language)
    out(json.dumps(data, ensure_ascii=False, indent=2))
    return 0


def _usage(a, cfg) -> int:
    path = Path(a.source) if a.source else None
    if len(a.files) != 1 or path is None:
        err("✖ report usage <issue> --from <file>")
        return 1
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as e:
        err("✖ " + i18n.t(cfg.language, "usage.read_failed", path=path, error=e.strerror or e))
        return 1
    try:
        json.loads(text)
    except ValueError:
        err("✖ " + i18n.t(cfg.language, "usage.invalid_json", path=path))
        return 1
    tid = norm_id(a.files[0])
    workflow.post_usage(get_alm(cfg), tid, evals.parse_usage(text), cfg.language)
    out(f"✔ posted to #{tid}")
    return 0


def _opinion(a, cfg) -> int:
    if len(a.files) != 1 or not a.source or not a.head:
        err("✖ report opinion <pr> --from <file> --head <sha>")
        return 1
    pr = norm_id(a.files[0])
    try:
        workflow.post_opinion(get_alm(cfg), pr, opinion.load(Path(a.source)), a.head, cfg.language)
    except reports.ReportError as e:
        err(f"✖ {a.source}\n" + "".join(f"   - {p}\n" for p in e.problems))
        return 1
    out(f"✔ posted to #{pr}")
    return 0


def cmd_report(a, cfg):
    if a.action == "opinion":
        return _opinion(a, cfg)
    if a.action == "usage":
        return _usage(a, cfg)
    if a.action == "draft":
        return _draft(a, cfg)
    if a.action == "extract" and _extract(a, cfg):
        return 1
    if a.action == "example":
        out(json.dumps(reports.BLOCKED_EXAMPLE if a.kind == "blocked" else reports.VERIFY_EXAMPLE, ensure_ascii=False, indent=2))
        return 0
    files = [Path(f) for f in a.files] or reports.find_reports(cfg.path("reports_dir"))
    if not files:
        err("no report files")
        return 1
    rc = 0
    for f in files:
        try:
            checkout = cfg.root if a.action == "validate" and not a.no_checkout else None
            data = reports.load(f, cfg.language, checkout)
        except reports.ReportError as e:
            rc = 1
            err(f"✖ {f}\n" + "".join(f"   - {p}\n" for p in e.problems))
            continue
        _handle(a, cfg, f, data)
    return rc


def register(sub) -> None:
    s = sub.add_parser("report", help="verify report / blocked report")
    s.add_argument("action", choices=["validate", "render", "post", "example", "extract", "draft", "usage", "opinion"])
    s.add_argument("files", nargs="*")
    s.add_argument("--task")
    s.add_argument("--kind", choices=["blocked", "verify"], default="blocked")
    s.add_argument("--base", default="origin/main")
    s.add_argument("--junit")
    s.add_argument("--run-url")
    s.add_argument("--branch", help="PR head branch (extract): agent/<N>-* requires `Closes #N` in the description")
    s.add_argument("--from", dest="source")
    s.add_argument("--head", help="commit the verifier looked at (opinion)")
    s.add_argument("--no-checkout", action="store_true",
                   help="the code under review is not checked out: skip checking that cited tests exist (extract, validate)")
    s.set_defaults(fn=cmd_report)
