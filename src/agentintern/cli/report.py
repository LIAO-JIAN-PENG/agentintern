from __future__ import annotations

import json
import sys
from pathlib import Path

from .. import reports, workflow
from ..alm import get_alm, norm_id
from .output import err, out


def _extract(a, cfg) -> int:
    found = reports.extract_from_pr(sys.stdin.read())
    dst = Path(a.files[0]) if a.files else cfg.path("reports_dir") / "pr-report.json"
    dst.parent.mkdir(parents=True, exist_ok=True)
    dst.write_text(found or "{}", encoding="utf-8")
    if found is None:
        err("✖ the PR description has no ```json verify-report or blocked-report block")
        return 1
    a.files = [str(dst)]
    a.action = "validate"
    return 0


def _handle(a, cfg, f: Path, data: dict) -> None:
    if a.action == "validate":
        out(f"✔ {f} ({data['kind']}, {reports.verdict(data)})")
    elif a.action == "render":
        out(reports.render(data, cfg.language))
    elif a.action == "post":
        tid = workflow.post_report(get_alm(cfg), cfg.labels, a.task or data["task"], data, cfg.language)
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


def cmd_report(a, cfg):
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
            data = reports.load(f)
        except reports.ReportError as e:
            rc = 1
            err(f"✖ {f}\n" + "".join(f"   - {p}\n" for p in e.problems))
            continue
        _handle(a, cfg, f, data)
    return rc


def register(sub) -> None:
    s = sub.add_parser("report", help="verify report / blocked report")
    s.add_argument("action", choices=["validate", "render", "post", "example", "extract", "draft"])
    s.add_argument("files", nargs="*")
    s.add_argument("--task")
    s.add_argument("--kind", choices=["blocked", "verify"], default="blocked")
    s.add_argument("--base", default="origin/main")
    s.add_argument("--junit")
    s.set_defaults(fn=cmd_report)
