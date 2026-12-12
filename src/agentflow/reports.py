from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from .markers import marker
from .premises import PREMISE_HINTS, Premise

PR_REPORT_BLOCK = re.compile(r"```json\s+(verify|blocked)-report\s*\n(.*?)\n```", re.DOTALL)
RISK = ("low", "medium", "high")
CRIT_STATUS = ("pass", "fail", "skip")


class ReportError(ValueError):
    def __init__(self, problems: list[str]):
        super().__init__("; ".join(problems))
        self.problems = problems


def _need(d: dict, key: str, typ: type | tuple, problems: list[str], where: str = "") -> Any:
    v = d.get(key)
    if v is None or (isinstance(v, (str, list)) and len(v) == 0):
        problems.append(f"missing field {where}{key}")
        return None
    if not isinstance(v, typ):
        problems.append(f"{where}{key} has the wrong type (expected {getattr(typ, '__name__', typ)})")
        return None
    return v


def validate(data: dict) -> dict:
    problems: list[str] = []
    kind = data.get("kind")
    if kind not in ("blocked", "verify"):
        raise ReportError(["kind must be 'blocked' or 'verify'"])
    _need(data, "task", str, problems)

    if kind == "blocked":
        cat = _need(data, "category", str, problems)
        if cat:
            try:
                data["category"] = Premise.parse(cat).value
            except ValueError as e:
                problems.append(str(e))
        _need(data, "stuck_at", str, problems)
        tried = _need(data, "tried", list, problems)
        for i, t in enumerate(tried or []):
            if not isinstance(t, dict) or not t.get("step") or not t.get("result"):
                problems.append(f"tried[{i}] needs step and result")
        _need(data, "needs", str, problems)
        _need(data, "next_step", str, problems)
        data.setdefault("done", [])

    else:
        crits = _need(data, "criteria", list, problems)
        for i, c in enumerate(crits or []):
            w = f"criteria[{i}]."
            if not isinstance(c, dict):
                problems.append(f"criteria[{i}] must be an object")
                continue
            _need(c, "text", str, problems, w)
            if c.get("status") not in CRIT_STATUS:
                problems.append(f"{w}status must be {'/'.join(CRIT_STATUS)}")
            if c.get("status") == "pass" and not c.get("evidence"):
                problems.append(f"{w}evidence: a passing criterion needs evidence (screenshot / log / test name)")
            if c.get("status") in ("fail", "skip") and not c.get("note"):
                problems.append(f"{w}note: a failed or skipped criterion needs a reason")
        risk = data.get("risk")
        if risk not in RISK:
            problems.append(f"risk must be {'/'.join(RISK)}")
        ch = data.get("change") or {}
        if not isinstance(ch, dict) or "files" not in ch:
            problems.append("change.files is required (number of files changed)")
        data.setdefault("anomalies", [])

    if problems:
        raise ReportError(problems)
    return data


def load(path: Path) -> dict:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as e:
        raise ReportError([f"{path} is not valid JSON: {e}"]) from e
    return validate(data)


def extract_from_pr(body: str) -> str | None:
    m = PR_REPORT_BLOCK.search(body)
    return m.group(2) if m else None


def find_reports(reports_dir: Path) -> list[Path]:
    return sorted(reports_dir.glob("*.json")) if reports_dir.is_dir() else []


def verdict(data: dict) -> str:
    if data["kind"] == "blocked":
        return "blocked"
    sts = [c["status"] for c in data["criteria"]]
    return "ready" if all(s == "pass" for s in sts) else "needs-work"


def render(data: dict) -> str:
    if data["kind"] == "blocked":
        tried = "\n".join(f"{i}. {t['step']}: {t['result']}" for i, t in enumerate(data["tried"], 1))
        done = "\n".join(f"- {d}" for d in data["done"]) or "- (none)"
        cat = data["category"]
        return (
            f"## 🚧 Blocked report | {data['task']}\n\n"
            f"| Field | Value |\n|---|---|\n"
            f"| Status | **BLOCKED** |\n| Category | `{cat}` |\n| Stuck at | {data['stuck_at']} |\n"
            f"| Needs | {data['needs']} |\n| Next step | {data['next_step']} |\n\n"
            f"**Tried**\n{tried}\n\n**Done (delivered, not discarded)**\n{done}\n\n"
            f"> Infrastructure fix: {PREMISE_HINTS[Premise.parse(cat)]}\n"
            f"{marker('blocked', category=cat)}\n"
        )
    icon = {"pass": "✅ pass", "fail": "❌ fail", "skip": "⏭️ skip"}
    rows = []
    for i, c in enumerate(data["criteria"], 1):
        ev = " ".join(f"[{e}]" if not str(e).startswith("http") else f"[evidence]({e})" for e in c.get("evidence", []))
        rows.append(f"| AC{i} | {c['text']} | {icon[c['status']]} | {ev} {c.get('note', '')} |")
    reg = data.get("regression") or {}
    ch = data["change"]
    anomalies = "\n".join(f"- {a}" for a in data["anomalies"]) or "- none"
    sens = ", ".join(ch.get("sensitive_paths", [])) or "none"
    header = f"## 🔎 Verify report | {data['task']}" + (f" | PR #{data['pr']}" if data.get("pr") else "")
    env = f"\nReview environment: {data['review_url']}\n" if data.get("review_url") else ""
    return (
        f"{header}\n{env}\n"
        f"| # | Acceptance criterion | Result | Evidence |\n|---|---|---|---|\n" + "\n".join(rows) + "\n\n"
        f"- Regression tests: {reg.get('passed', '?')}/{reg.get('total', '?')}\n"
        f"- Change size: {ch['files']} files, +{ch.get('additions', 0)} / -{ch.get('deletions', 0)}; sensitive paths: {sens}\n"
        f"- Risk: **{data['risk']}**\n\n**Anomalies**\n{anomalies}\n\n"
        f"{marker('verify', verdict=verdict(data), risk=data['risk'])}\n"
    )


BLOCKED_EXAMPLE = {
    "kind": "blocked",
    "task": "#12",
    "category": "verification",
    "stuck_at": "the test environment needs a manual deploy, so the changed behavior cannot be confirmed",
    "tried": [
        {"step": "local build and unit tests", "result": "passed (log in artifacts/test.log)"},
        {"step": "trigger the test-environment pipeline", "result": "403"},
    ],
    "needs": "permission to trigger the pipeline, or auto-deploy after merge",
    "done": ["PR #31 (code and unit tests, awaiting verification)"],
    "next_step": "deploy manually and reply \"deployed\"; the agent then continues verifying",
}

VERIFY_EXAMPLE = {
    "kind": "verify",
    "task": "#12",
    "pr": 31,
    "criteria": [
        {"text": "audit JSON output contains a stage field", "status": "pass", "evidence": ["tests/test_audit.py::test_json"]},
        {"text": "a repo without CLAUDE.md is rated S0", "status": "pass", "evidence": ["tests/test_audit.py::test_empty"]},
    ],
    "regression": {"passed": 42, "total": 42},
    "anomalies": [],
    "change": {"files": 3, "additions": 80, "deletions": 4, "sensitive_paths": []},
    "risk": "low",
}
