from __future__ import annotations

import json
import subprocess
from collections.abc import Callable
from datetime import UTC, datetime, timedelta

from .. import i18n, markers
from ..config import Config
from .model import FAIL, PASS, WARN, Check

Runner = Callable[[list[str]], str]

CI_WORKFLOW = "ci"
RECENT_RUNS = 5


def gh_runner(args: list[str]) -> str:
    p = subprocess.run(["gh", *args], capture_output=True, text=True, check=False)
    if p.returncode != 0:
        raise RuntimeError(p.stderr.strip())
    return p.stdout


def _recent_ci_runs(runner: Runner) -> list[dict]:
    raw = runner(["run", "list", "--workflow", CI_WORKFLOW, "--limit", str(RECENT_RUNS),
                  "--json", "conclusion,url,status"])
    return json.loads(raw)


def apply(checks: list[Check], cfg: Config, runner: Runner = gh_runner) -> None:
    say = lambda key, **kw: i18n.t(cfg.language, key, **kw)  # noqa: E731
    apply_execution_records(checks, cfg, runner)
    ci = next((c for c in checks if c.id == "verify.ci"), None)
    if ci is None:
        return
    try:
        runs = _recent_ci_runs(runner)
    except (RuntimeError, OSError, ValueError) as e:
        ci.evidence = f"{ci.evidence}; {say('evidence.ci.unavailable', error=e)}".lstrip("; ")
        return
    finished = [r for r in runs if r.get("conclusion")]
    if not finished:
        ci.evidence = f"{ci.evidence}; {say('evidence.ci.none')}".lstrip("; ")
        return
    latest = finished[0]
    ci.evidence = f"{ci.evidence}; {say('evidence.ci.latest', conclusion=latest['conclusion'], url=latest.get('url', ''))}".lstrip("; ")
    if len(finished) >= RECENT_RUNS and all(r["conclusion"] == "failure" for r in finished):
        ci.evidence += f"; {say('evidence.ci.all_failed', n=RECENT_RUNS)}"
        if ci.status == PASS:
            ci.status = WARN


OPS_WORKFLOW = "ops"
WEEKLY_STEP = "weekly metrics"
WEEKLY_WINDOW_DAYS = 8
ISSUE_LIMIT = 100
RUN_LIMIT = 100
RECENT_PRS = 30
EVIDENCE_ERRORS = (RuntimeError, OSError, ValueError, TypeError, KeyError, AttributeError)


def _note(check: Check, text: str) -> None:
    check.evidence = f"{check.evidence}; {text}".lstrip("; ")


def _require(check: Check, proven: bool, text: str) -> None:
    _note(check, text)
    if not proven and check.status == PASS:
        check.status = FAIL


def _unavailable(check: Check, say, error: Exception) -> None:
    _note(check, say("evidence.unavailable", error=error))
    if check.status == PASS:
        check.status = FAIL


def _ci_retry_record(issues: list[dict]) -> tuple[dict | None, bool]:
    latest: dict | None = None
    for issue in issues:
        comments = issue.get("comments") or []
        for i, c in enumerate(comments):
            if not markers.CI_RETRY.search(c.get("body", "")):
                continue
            verified = any(markers.VERIFY.search(later.get("body", "")) for later in comments[i + 1:])
            record = {"when": c.get("createdAt", ""), "url": c.get("url") or issue.get("url", ""), "verified": verified}
            if latest is None or (verified, record["when"]) > (latest["verified"], latest["when"]):
                latest = record
    return latest, bool(latest and latest["verified"])


def _check_feedback_ci(check: Check, say, runner: Runner) -> None:
    try:
        issues = json.loads(runner(["issue", "list", "--state", "all", "--limit", str(ISSUE_LIMIT),
                                    "--json", "number,url,comments"]))
        record, proven = _ci_retry_record(issues)
    except EVIDENCE_ERRORS as e:
        _unavailable(check, say, e)
        return
    if record is None:
        _require(check, False, say("evidence.none"))
        return
    key = "evidence.feedback_ci.ok" if proven else "evidence.feedback_ci.unverified"
    _require(check, proven, say(key, when=record["when"], url=record["url"]))


def _parse_time(value: str) -> datetime:
    parsed = datetime.fromisoformat(value)
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=UTC)


def _successful_ops_runs(runner: Runner, *extra: str) -> list[dict]:
    raw = runner(["run", "list", "--workflow", OPS_WORKFLOW, "--status", "success", *extra,
                  "--limit", str(RUN_LIMIT), "--json", "databaseId,createdAt,url,event"])
    return sorted(json.loads(raw), key=lambda r: r["createdAt"], reverse=True)


def _check_feedback_stuck(check: Check, say, cfg: Config, runner: Runner, now: datetime) -> None:
    hours = cfg["stuck"]["evidence_max_hours"]
    try:
        runs = _successful_ops_runs(runner, "--event", "schedule")
        latest = runs[0] if runs else None
        fresh = latest is not None and now - _parse_time(latest["createdAt"]) <= timedelta(hours=hours)
    except EVIDENCE_ERRORS as e:
        _unavailable(check, say, e)
        return
    if latest is None:
        _require(check, False, say("evidence.none"))
    elif fresh:
        _require(check, True, say("evidence.stuck.ok", when=latest["createdAt"], url=latest["url"]))
    else:
        _require(check, False, say("evidence.stuck.stale", when=latest["createdAt"], url=latest["url"], hours=hours))


def _weekly_step_succeeded(runner: Runner, run_id: object) -> bool:
    jobs = json.loads(runner(["run", "view", str(run_id), "--json", "jobs"]))["jobs"]
    return any(s.get("name") == WEEKLY_STEP and s.get("conclusion") == "success"
               for j in jobs for s in j.get("steps", []))


def _check_scale_metrics(check: Check, say, runner: Runner, now: datetime) -> None:
    window = timedelta(days=WEEKLY_WINDOW_DAYS)
    try:
        runs = [r for r in _successful_ops_runs(runner) if now - _parse_time(r["createdAt"]) <= window]
        found = next((r for r in runs if _weekly_step_succeeded(runner, r["databaseId"])), None)
    except EVIDENCE_ERRORS as e:
        _unavailable(check, say, e)
        return
    if found is None:
        _require(check, False, say("evidence.scale_metrics.none", days=WEEKLY_WINDOW_DAYS))
    else:
        _require(check, True, say("evidence.scale_metrics.ok", when=found["createdAt"], url=found["url"]))


def _login_aliases(login: str) -> set[str]:
    aliases = {login}
    if login.endswith("[bot]"):
        aliases.add(f"app/{login.removesuffix('[bot]')}")
    if login.startswith("app/"):
        aliases.add(f"{login.removeprefix('app/')}[bot]")
    return aliases


def _check_perm_identity(check: Check, say, cfg: Config, runner: Runner) -> None:
    login = cfg["alm"].get("agent_login")
    if not login:
        _require(check, False, say("evidence.perm_identity.unset"))
        return
    try:
        prs = json.loads(runner(["pr", "list", "--state", "all", "--limit", str(RECENT_PRS),
                                 "--json", "number,url,author"]))
        aliases = _login_aliases(login)
        found = next((pr for pr in prs if (pr.get("author") or {}).get("login") in aliases), None)
    except EVIDENCE_ERRORS as e:
        _unavailable(check, say, e)
        return
    if found is None:
        _require(check, False, say("evidence.perm_identity.none", login=login, n=RECENT_PRS))
    else:
        _require(check, True, say("evidence.perm_identity.ok", login=login, url=found["url"]))


def apply_execution_records(checks: list[Check], cfg: Config, runner: Runner = gh_runner,
                            now: datetime | None = None) -> None:
    say = lambda key, **kw: i18n.t(cfg.language, key, **kw)  # noqa: E731
    moment = now or datetime.now(UTC)
    by_id = {c.id: c for c in checks}
    if "feedback.ci" in by_id:
        _check_feedback_ci(by_id["feedback.ci"], say, runner)
    if "feedback.stuck" in by_id:
        _check_feedback_stuck(by_id["feedback.stuck"], say, cfg, runner, moment)
    if "scale.metrics" in by_id:
        _check_scale_metrics(by_id["scale.metrics"], say, runner, moment)
    if "perm.identity" in by_id:
        _check_perm_identity(by_id["perm.identity"], say, cfg, runner)
