from __future__ import annotations

import ast
import json
import re
import subprocess
import xml.etree.ElementTree as ET
from functools import partial
from pathlib import Path
from typing import Any

from . import i18n
from .classify import acceptance_criteria, match_risk
from .markers import marker
from .premises import Premise

PR_REPORT_BLOCK = re.compile(r"```json\s+(verify|blocked)-report\s*\n(.*?)\n```", re.DOTALL)
URL = re.compile(r"[A-Za-z][A-Za-z0-9+.-]*://[!-~]+")
TEST_REF = re.compile(
    r"([\w./-]+?\.py)(?![A-Za-z0-9_]|\.[A-Za-z0-9_])"
    r"((?:::(?:(?![^\x00-\x7f][A-Za-z0-9_.-]+(?:/|\.py))\w)+)*)"
    r"(?:\[[^\]]*\])?"
)
NON_ASCII = re.compile(r"[^\x00-\x7f]+")
DEFINITIONS = (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)
EVAL_RUN_FILE = "eval-run.json"
EVAL_RUN_DIR = "eval-run"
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


def _statements(body: list):
    for node in body:
        yield node
        if not isinstance(node, DEFINITIONS):
            yield from _statements([c for c in ast.iter_child_nodes(node)
                                    if isinstance(c, (ast.stmt, ast.excepthandler, ast.match_case))])


def _is_named(written: str, name: str) -> bool:
    return written == name or (written.startswith(name) and not written[len(name)].isascii())


def _may_import(statements: list, written: str) -> bool:
    return any(a.name == "*" or _is_named(written, a.asname or a.name)
               for s in statements if isinstance(s, (ast.Import, ast.ImportFrom)) for a in s.names)


def _may_inherit(node: ast.AST) -> bool:
    return isinstance(node, ast.ClassDef) and any(
        not (isinstance(b, ast.Name) and b.id == "object") for b in node.bases)


def _may_define(path: Path, names: list[str]) -> bool:
    if not names:
        return True
    try:
        scopes = [ast.parse(path.read_bytes())]
    except (OSError, SyntaxError, ValueError):
        return False
    for name in names:
        statements = [s for scope in scopes for s in _statements(scope.body)]
        found = [s for s in statements if isinstance(s, DEFINITIONS) and _is_named(name, s.name)]
        if not found:
            return _may_import(statements, name) or any(map(_may_inherit, scopes))
        scopes = found
    return True


def _referenced_path(token: str, root: Path) -> str:
    suffixes = [token, *(token[m.end():] for m in NON_ASCII.finditer(token))]
    ascii_start = (s for s in suffixes if s.split("/")[0] and s.split("/")[0].isascii())
    return next((s for s in suffixes if (root / s).is_file()), next(ascii_start, token))


def _missing_tests(evidence: list, root: Path) -> list[str]:
    missing = []
    for item in evidence:
        for token, names in TEST_REF.findall(URL.sub(" ", str(item))):
            path = _referenced_path(token, root)
            if not names and "tests" not in Path(path).parts[:-1]:
                continue
            if not (root / path).is_file() or not _may_define(root / path, names.split("::")[1:]):
                missing.append(path + names)
    return list(dict.fromkeys(missing))


def validate(data: dict, language: str = i18n.DEFAULT, root: Path | None = None) -> dict:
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
            evidence = c.get("evidence", [])
            if not isinstance(evidence, list):
                problems.append(i18n.t(language, "report.invalid.evidence_not_list", index=i))
            elif root is not None:
                problems += [i18n.t(language, "report.invalid.missing_test", index=i, ref=ref)
                             for ref in _missing_tests(evidence, root)]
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


def load(path: Path, language: str = i18n.DEFAULT, root: Path | None = None) -> dict:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as e:
        raise ReportError([f"{path} is not valid JSON: {e}"]) from e
    return validate(data, language, root)


def extract_from_pr(body: str) -> str | None:
    m = PR_REPORT_BLOCK.search(body)
    return m.group(2) if m else None


def issue_of_branch(branch: str) -> str | None:
    m = re.fullmatch(r"agent/(\d+)-.+", branch)
    return m.group(1) if m else None


def closes_issue(body: str, issue: str) -> bool:
    return re.search(rf"(?i)\b(?:close[sd]?|fix(?:e[sd])?|resolve[sd]?):?\s+#{issue}(?!\d)", body) is not None


def find_reports(reports_dir: Path) -> list[Path]:
    if not reports_dir.is_dir():
        return []
    return sorted(p for p in reports_dir.glob("*.json") if p.is_file() and p.name != EVAL_RUN_FILE)


def verdict(data: dict) -> str:
    if data["kind"] == "blocked":
        return "blocked"
    sts = [c["status"] for c in data["criteria"]]
    return "ready" if all(s == "pass" for s in sts) else "needs-work"


def render(data: dict, language: str = i18n.DEFAULT) -> str:
    return (_render_blocked if data["kind"] == "blocked" else _render_verify)(data, partial(i18n.t, language))


def _render_blocked(data: dict, say) -> str:
    tried = "\n".join(f"{i}. {t['step']}: {t['result']}" for i, t in enumerate(data["tried"], 1))
    done = "\n".join(f"- {d}" for d in data["done"]) or f"- {say('common.none')}"
    cat = data["category"]
    rows = [
        say("report.blocked.status"),
        say("report.blocked.category", category=cat),
        say("report.blocked.stuck_at", value=data["stuck_at"]),
        say("report.blocked.needs", value=data["needs"]),
        say("report.blocked.next_step", value=data["next_step"]),
    ]
    return (
        f"{say('report.blocked.title', task=data['task'])}\n\n"
        f"{say('report.field_header')}\n" + "\n".join(rows) + "\n\n"
        f"{say('report.blocked.tried')}\n{tried}\n\n{say('report.blocked.done')}\n{done}\n\n"
        f"{say('report.blocked.fix', hint=say(f'premise.hint.{Premise.parse(cat).value}'))}\n"
        f"{marker('blocked', category=cat)}\n"
    )


def _evidence(items: list, say) -> str:
    return " ".join(f"[{say('report.verify.evidence')}]({e})" if str(e).startswith("http") else f"[{e}]" for e in items)


def _criterion_row(i: int, c: dict, say) -> str:
    status = say("report.status." + c["status"])
    return f"| AC{i} | {c['text']} | {status} | {_evidence(c.get('evidence', []), say)} {c.get('note', '')} |"


def _render_verify(data: dict, say) -> str:
    rows = [_criterion_row(i, c, say) for i, c in enumerate(data["criteria"], 1)]
    reg = data.get("regression") or {}
    ch = data["change"]
    anomalies = "\n".join(f"- {a}" for a in data["anomalies"]) or f"- {say('common.none_word')}"
    sensitive = ", ".join(ch.get("sensitive_paths", [])) or say("common.none_word")
    change = say("report.verify.change", files=ch["files"], additions=ch.get("additions", 0),
                 deletions=ch.get("deletions", 0), sensitive=sensitive)
    header = say("report.verify.title", task=data["task"]) + (say("report.verify.pr", pr=data["pr"]) if data.get("pr") else "")
    env = f"\n{say('report.verify.review_env', url=data['review_url'])}\n" if data.get("review_url") else ""
    return (
        f"{header}\n{env}\n"
        f"{say('report.verify.table_header')}\n" + "\n".join(rows) + "\n\n"
        f"{say('report.verify.regression', passed=reg.get('passed', '?'), total=reg.get('total', '?'))}\n"
        f"{change}\n"
        f"{say('report.verify.risk', risk=say('risk.' + data['risk']))}\n\n"
        f"{say('report.verify.anomalies')}\n{anomalies}\n\n"
        f"{marker('verify', verdict=verdict(data), risk=data['risk'])}\n"
    )


MEDIUM_RISK_FILES = 5

def git_numstat(root: Path, base: str) -> str:
    p = subprocess.run(["git", "-C", str(root), "diff", "--numstat", "-z", "--no-renames", f"{base}...HEAD"],
                       capture_output=True, text=True, check=False)
    if p.returncode:
        raise RuntimeError(f"git diff --numstat {base}...HEAD: {p.stderr.strip()}")
    return p.stdout


def parse_numstat(text: str) -> tuple[list[str], int, int]:
    paths, additions, deletions = [], 0, 0
    for line in text.split("\0"):
        parts = line.split("\t", 2)
        if len(parts) != 3:
            continue
        add, dele, path = parts
        additions += int(add) if add.isdigit() else 0
        deletions += int(dele) if dele.isdigit() else 0
        paths.append(path)
    return paths, additions, deletions


def parse_junit(text: str) -> dict:
    root = ET.fromstring(text)
    suites = [root] if root.tag == "testsuite" else root.iter("testsuite")
    total = failed = 0
    for s in suites:
        if root.tag == "testsuites" and s is not root and any(a.tag == "testsuite" for a in s.iter() if a is not s):
            continue
        total += int(s.get("tests", 0))
        failed += int(s.get("failures", 0)) + int(s.get("errors", 0)) + int(s.get("skipped", 0))
    return {"passed": total - failed, "total": total}


def draft(task: str, issue_body: str, numstat: str, high_globs: list[str], junit_xml: str | None = None,
          language: str = i18n.DEFAULT) -> dict:
    paths, additions, deletions = parse_numstat(numstat)
    sensitive = match_risk(paths, high_globs)
    risk = "high" if sensitive else "medium" if len(paths) > MEDIUM_RISK_FILES else "low"
    note = i18n.t(language, "report.draft.unverified")
    data: dict = {
        "kind": "verify",
        "task": f"#{task}",
        "criteria": [{"text": t, "status": "skip", "note": note} for t in acceptance_criteria(issue_body)],
        "anomalies": [],
        "change": {"files": len(paths), "additions": additions, "deletions": deletions, "sensitive_paths": sensitive},
        "risk": risk,
    }
    if junit_xml is not None:
        data["regression"] = parse_junit(junit_xml)
    return validate(data)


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
