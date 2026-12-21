from __future__ import annotations

import json
from pathlib import Path

from . import i18n
from .reports import ReportError

VERDICTS = ("mergeable", "needs_changes")
SEVERITIES = ("blocker", "minor")
TEXT_LIMIT = 1500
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


def _inert(value: object) -> str:
    text = " ".join(str(value or "").split())
    if len(text) > TEXT_LIMIT:
        text = text[:TEXT_LIMIT] + "…"
    return text.replace("<", "<\u200b").replace("@", "@\u200b")


def _finding(f: dict, say) -> str:
    confirmed = say("opinion.ran" if f.get("confirmed_by") == "ran" else "opinion.read")
    lines = [f"- **{_inert(f['problem'])}** ({confirmed})"]
    lines += [f"  - {say(key)}{_inert(f[field])}" for field, key in
              (("situation", "opinion.situation"), ("evidence", "opinion.evidence")) if f.get(field)]
    return "\n".join(lines)


def render(data: dict, language: str = i18n.DEFAULT) -> str:
    def say(key: str, **params) -> str:
        return i18n.t(language, key, **params)

    by_severity = {s: [f for f in data["findings"] if f["severity"] == s] for s in SEVERITIES}
    parts = [say("opinion.title"), say(f"opinion.verdict.{data['verdict']}")]
    if blockers := by_severity["blocker"][:FINDINGS_LIMIT]:
        parts.append("\n".join([say("opinion.blockers"), "", *(_finding(f, say) for f in blockers)]))
    if minors := by_severity["minor"][:FINDINGS_LIMIT]:
        listed = "\n".join(_finding(f, say) for f in minors)
        parts.append(f"<details><summary>{say('opinion.minors', n=len(minors))}</summary>\n\n{listed}\n\n</details>")
    parts.append(say("opinion.footer", cost=data.get("cost_usd") or 0, seconds=data.get("duration_s") or 0))
    return "\n\n".join(parts)
