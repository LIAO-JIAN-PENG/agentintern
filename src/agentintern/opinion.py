from __future__ import annotations

import json
from pathlib import Path

from . import i18n
from .reports import ReportError

VERDICTS = ("mergeable", "needs_changes")
SEVERITIES = ("blocker", "minor")
TEXT_LIMIT = 800
FINDINGS_LIMIT = 10


def validate(data: object) -> dict:
    if not isinstance(data, dict):
        raise ReportError(["the opinion must be a JSON object"])
    problems = []
    if data.get("verdict") not in VERDICTS:
        problems.append(f"verdict must be {'/'.join(VERDICTS)}")
    findings = data.get("findings")
    if not isinstance(findings, list):
        problems.append("findings must be a list")
        findings = []
    for i, f in enumerate(findings):
        if not isinstance(f, dict) or f.get("severity") not in SEVERITIES or not f.get("problem"):
            problems.append(f"findings[{i}] needs problem and severity ({'/'.join(SEVERITIES)})")
    if problems:
        raise ReportError(problems)
    return data


def load(path: Path) -> dict:
    try:
        return validate(json.loads(path.read_text(encoding="utf-8")))
    except ValueError as e:
        raise e if isinstance(e, ReportError) else ReportError([f"{path} is not valid JSON: {e}"]) from e


def verdict(data: dict) -> str:
    return "needs_changes" if any(f["severity"] == "blocker" for f in data["findings"]) else "mergeable"


def _inert(value: object) -> str:
    text = " ".join(str(value or "").split())
    if len(text) > TEXT_LIMIT:
        text = text[:TEXT_LIMIT] + "…"
    for raw, safe in (("\\", "\\\\"), ("[", "\\["), ("]", "\\]"), ("<", "<\u200b"), ("@", "@\u200b"), ("#", "#\u200b")):
        text = text.replace(raw, safe)
    return text


def _finding(f: dict, say) -> str:
    confirmed = say("opinion.ran" if f.get("confirmed_by") == "ran" else "opinion.read")
    lines = [f"- **{_inert(f['problem'])}** ({confirmed})"]
    lines += [f"  - {say(key)}{_inert(f[field])}" for field, key in
              (("situation", "opinion.situation"), ("evidence", "opinion.evidence")) if f.get(field)]
    return "\n".join(lines)


def render(data: dict, language: str = i18n.DEFAULT) -> str:
    def say(key: str, **params) -> str:
        return i18n.t(language, key, **params)

    def listed(findings: list) -> str:
        hidden = len(findings) - FINDINGS_LIMIT
        more = [say("opinion.more", n=hidden)] if hidden > 0 else []
        return "\n".join([*(_finding(f, say) for f in findings[:FINDINGS_LIMIT]), *more])

    by_severity = {s: [f for f in data["findings"] if f["severity"] == s] for s in SEVERITIES}
    parts = [say("opinion.title"), say(f"opinion.verdict.{verdict(data)}")]
    if blockers := by_severity["blocker"]:
        parts.append("\n".join([say("opinion.blockers"), "", listed(blockers)]))
    if minors := by_severity["minor"]:
        parts.append(f"<details><summary>{say('opinion.minors', n=len(minors))}</summary>\n\n{listed(minors)}\n\n</details>")
    parts.append(say("opinion.footer", cost=data.get("cost_usd") or 0, seconds=data.get("duration_s") or 0))
    return "\n\n".join(parts)
