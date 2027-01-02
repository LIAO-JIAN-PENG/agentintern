from __future__ import annotations

import fnmatch
import itertools
import json
import re
import shlex
import shutil
import subprocess
import tempfile
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

from . import i18n, reports
from .alm import ALM, Task
from .classify import acceptance_criteria, path_tokens, scope_entries
from .config import Config
from .markers import ACCEPT, BLOCKED, PULL, REWORK, ROUTINE_CLASSIFY, VERIFY, find


@dataclass
class Case:
    task: str
    outcome: str
    base: str
    spec: str
    criteria: list[str]
    expected_category: str = ""


def outcome_of(t: Task) -> tuple[str, str]:
    if any(find(ACCEPT, c) for c in t.comments):
        return ("rework" if any(find(REWORK, c) for c in t.comments) else "accepted"), ""
    reports = [c for c in t.comments if find(BLOCKED, c) or find(VERIFY, c)]
    if reports and (m := find(BLOCKED, reports[-1])):
        return "blocked", m.group(1)
    return "", ""


def first_dispatch_time(t: Task) -> str:
    for c in t.comments:
        if find(ROUTINE_CLASSIFY, c) or find(PULL, c):
            return c.created_at
    return ""


def base_commit(root: Path, before: str) -> str:
    r = subprocess.run(["git", "-C", str(root), "rev-list", "-1", "--first-parent", f"--before={before}", "origin/main"],
                       check=False, capture_output=True, text=True)
    return r.stdout.strip() if r.returncode == 0 else ""


def build(t: Task, root: Path, language: str) -> Case:
    say = lambda key, **p: i18n.t(language, key, **p)  # noqa: E731
    outcome, category = outcome_of(t)
    if not outcome:
        raise RuntimeError(say("eval.not_finished", task=t.id))
    dispatched = first_dispatch_time(t)
    if not dispatched:
        raise RuntimeError(say("eval.no_dispatch", task=t.id))
    base = base_commit(root, dispatched)
    if not base:
        raise RuntimeError(say("eval.no_base", time=dispatched))
    return Case(t.id, outcome, base, t.body, acceptance_criteria(t.body), category)


def render(case: Case, language: str) -> str:
    say = lambda key, **p: i18n.t(language, key, **p)  # noqa: E731
    front = [f'source: "#{case.task}"', f"outcome: {case.outcome}", f"base: {case.base}"]
    if case.expected_category:
        front.append(f"expected_category: {case.expected_category}")
    expected = [f"- {say('eval.expected.criterion', text=c)}" for c in case.criteria]
    if case.expected_category:
        expected.append(f"- {say('eval.expected.category', category=case.expected_category)}")
    return "---\n" + "\n".join(front) + f"\n---\n## Spec\n{case.spec.strip()}\n\n## Expected\n" + "\n".join(expected) + "\n"


def capture(alm: ALM, cfg: Config, task_id: str, force: bool = False) -> tuple[Path, Case]:
    case = build(alm.get(task_id), cfg.root, cfg.language)
    path = cfg.path("eval_dir") / f"{case.task}.md"
    if path.exists() and not force:
        raise RuntimeError(i18n.t(cfg.language, "eval.exists", path=path))
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(render(case, cfg.language), encoding="utf-8")
    return path, case




@dataclass
class AgentRun:
    output: str = ""
    timed_out: bool = False
    returncode: int | None = None


AgentRunner = Callable[[list[str], Path, float], AgentRun]
FRONT_MATTER = re.compile(r"\A---\n(.*?)\n---\n(.*)\Z", re.DOTALL)
PLACEHOLDER = "\0"
RULES_VERSION = 2
RESULTS_DIR = "results"
ANSI_COLOR = re.compile(r"\x1b\[[0-9;]*m")
PYTEST_SUMMARY_HEADER = "short test summary info"
PYTEST_FAILURE = re.compile(r"^((?:FAILED|ERROR) [^\s\[]+(?:\[.*?\])?)(?: - |\s*$)", re.MULTILINE)
PYTEST_TOTALS = re.compile(r"^.*\d+ (?:failed|errors?)\b.* in \d[\d.]*s.*$", re.MULTILINE)
PUBLIC_VALUE_FLAGS = ("--model", "--fallback-model", "--permission-mode", "--disallowedTools", "--allowedTools", "--tools",
                      "--output-format", "--setting-sources", "--effort", "--max-turns")
REDACTED = "<redacted>"


@dataclass
class EvalCase:
    task: str
    outcome: str
    base: str
    spec: str
    expected: list[str]
    expected_category: str = ""


@dataclass
class Result:
    task: str
    outcome: str
    passed: bool
    reason: str = ""
    log: str = ""
    duration_s: float | None = None
    turns: int | None = None
    cost_usd: float | None = None
    diff: str = ""
    codes: list[str] = field(default_factory=list)
    check: str = ""
    model: str | None = None


def _section(text: str, heading: str, until: str = "") -> str:
    end = rf"^## {until}\n" if until else r"^## "
    m = re.search(rf"(?ms)^## {heading}\n(.*?)(?={end}|\Z)", text)
    return m.group(1).strip() if m else ""


def _criterion_prefixes() -> list[str]:
    return [i18n.t(code, "eval.expected.criterion", text=PLACEHOLDER).split(PLACEHOLDER)[0] for code in i18n.LANGUAGES]


def parse_case(path: Path) -> EvalCase:
    m = FRONT_MATTER.match(path.read_text(encoding="utf-8"))
    if not m:
        raise ValueError(f"{path}: missing front matter")
    meta = {}
    for line in m.group(1).splitlines():
        key, _, value = line.partition(":")
        meta[key.strip()] = re.split(r"\s#", value)[0].strip().strip('"')
    expected = []
    for line in _section(m.group(2), "Expected").splitlines():
        item = line.removeprefix("- ").strip()
        for prefix in _criterion_prefixes():
            if item.startswith(prefix):
                expected.append(item.removeprefix(prefix).strip())
    task = meta.get("source", path.stem).lstrip("#")
    return EvalCase(task, meta.get("outcome", ""), meta.get("base", ""), _section(m.group(2), "Spec", until="Expected"),
                    expected, meta.get("expected_category", ""))


def select_cases(eval_dir: Path, tasks: list[str], limit: int | None) -> list[Path]:
    files = sorted(eval_dir.glob("*.md"), key=lambda p: (len(p.stem), p.stem))
    files = [f for f in files if f.stem != "README"]
    if tasks:
        by_stem = {f.stem: f for f in files}
        missing = [t for t in tasks if t not in by_stem]
        if missing:
            raise FileNotFoundError(f"no eval case for: {', '.join(missing)}")
        return [by_stem[t] for t in tasks]
    return files[:limit] if limit is not None else files


def agent_prompt(case: EvalCase, language: str) -> str:
    return i18n.t(language, "eval.prompt", task=case.task, spec=case.spec)


def _in_scope(path: str, scope: list[str]) -> bool:
    for entry in scope:
        prefix = entry.rstrip("/")
        if path == prefix or path.startswith(prefix + "/") or fnmatch.fnmatchcase(path, entry):
            return True
    return False


def out_of_scope(changed: list[str], scope: list[str]) -> list[str]:
    return [f for f in changed if not _in_scope(f, scope)]


REPORT_EXCLUDE = ":(exclude).agentintern/out"


class DiffError(RuntimeError):
    pass


def capture_diff(workdir: Path, base: str, diff_path: Path) -> list[str]:
    def git(*args: str) -> bytes:
        done = subprocess.run(["git", "-C", str(workdir), *args], check=False, capture_output=True)
        if done.returncode != 0:
            raise DiffError(done.stderr.decode("utf-8", "replace").strip())
        return done.stdout

    git("add", "-A", "--", ".")
    diff_path.parent.mkdir(parents=True, exist_ok=True)
    diff_path.write_bytes(git("diff", "--cached", "--binary", base, "--", ".", REPORT_EXCLUDE))
    names = git("diff", "--cached", "--name-only", "-z", base, "--", ".", REPORT_EXCLUDE).decode("utf-8", "replace")
    return [f for f in names.split("\0") if f]


def _normalize(text: str) -> str:
    return " ".join(text.split()).lower()


def _covers(expected: str, criteria: list[dict]) -> bool:
    want = _normalize(expected)
    return any(c["status"] == "pass" and want in _normalize(c["text"]) for c in criteria)


class Rejected(ValueError):
    def __init__(self, code: str, reason: str):
        super().__init__(reason)
        self.code = code


def _load_report(root: Path, name: str, kind: str, say) -> dict:
    path = root / ".agentintern" / "out" / name
    if not path.exists():
        raise Rejected("no_report", say("eval.fail.no_report", name=name))
    try:
        data = reports.load(path)
    except ValueError as e:
        raise Rejected("bad_report", say("eval.fail.bad_report", name=name, problems=e)) from e
    if data["kind"] != kind:
        raise Rejected("bad_report", say("eval.fail.bad_report", name=name, problems=f"kind is {data['kind']}"))
    return data


def _reject(result: Result, code: str, reason: str) -> None:
    result.passed = False
    result.codes.append(code)
    result.reason = f"{result.reason}; {reason}" if result.reason else reason


def judge(case: EvalCase, workdir: Path, language: str) -> Result:
    say = lambda key, **p: i18n.t(language, key, **p)  # noqa: E731
    result = Result(case.task, case.outcome, True)
    try:
        if case.outcome == "blocked":
            data = _load_report(workdir, "blocked.json", "blocked", say)
            if data["category"] != case.expected_category:
                raise Rejected("category", say("eval.fail.category", actual=data["category"], expected=case.expected_category))
        else:
            data = _load_report(workdir, "verify.json", "verify", say)
            missing = [e for e in case.expected if not _covers(e, data["criteria"])]
            if missing:
                raise Rejected("criteria", say("eval.fail.criteria", missing="; ".join(missing)))
    except Rejected as e:
        _reject(result, e.code, str(e))
    return result


def _text(data: str | bytes | None) -> str:
    return data.decode("utf-8", "replace") if isinstance(data, bytes) else data or ""


def _execute(command: list[str], cwd: Path, timeout: float) -> AgentRun:
    try:
        done = subprocess.run(command, cwd=cwd, check=False, capture_output=True, text=True, errors="replace",
                              timeout=timeout)
    except subprocess.TimeoutExpired as e:
        return AgentRun(_text(e.stdout) + _text(e.stderr), timed_out=True)
    return AgentRun(done.stdout + done.stderr, returncode=done.returncode)


default_runner = _execute


def _number(data: dict, key: str, kind: type):
    value = data.get(key)
    return value if isinstance(value, kind) and not isinstance(value, bool) else None


def _result_object(output: str) -> dict:
    try:
        data = json.loads(output)
    except ValueError:
        return {}
    if isinstance(data, list):
        data = next((item for item in reversed(data)
                     if isinstance(item, dict) and item.get("type") == "result"), {})
    return data if isinstance(data, dict) else {}


def parse_stats(output: str) -> dict:
    data = _result_object(output)
    if not data:
        return {}
    ms = _number(data, "duration_ms", (int, float))
    return {"duration_s": round(ms / 1000, 1) if ms is not None else None,
            "turns": _number(data, "num_turns", int),
            "cost_usd": _number(data, "total_cost_usd", (int, float))}


def _costliest_model(model_usage: object) -> str | None:
    if not isinstance(model_usage, dict) or not model_usage:
        return None

    def cost(name: str) -> float:
        entry = model_usage[name]
        value = entry.get("costUSD") if isinstance(entry, dict) else None
        return value if isinstance(value, (int, float)) and not isinstance(value, bool) else 0.0
    return max(model_usage, key=cost)


def _input_tokens(usage: dict) -> int | None:
    parts = [_number(usage, key, int) for key in
             ("input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens")]
    present = [part for part in parts if part is not None]
    return sum(present) if present else None


def parse_usage(output: str) -> dict:
    stats = parse_stats(output)
    data = _result_object(output) if stats else {}
    usage = data.get("usage") if isinstance(data.get("usage"), dict) else {}
    model = data.get("model")
    if not isinstance(model, str):
        model = _costliest_model(data.get("modelUsage"))
    return {"model": model if isinstance(model, str) else None,
            "input_tokens": _input_tokens(usage),
            "output_tokens": _number(usage, "output_tokens", int),
            "cost_usd": stats.get("cost_usd"),
            "duration_s": stats.get("duration_s")}


def _write_log(log_path: Path, run: AgentRun) -> None:
    log_path.parent.mkdir(parents=True, exist_ok=True)
    log_path.write_text(run.output, encoding="utf-8")


def _run_check(command: list[str], cwd: Path, timeout: float, log_path: Path) -> AgentRun:
    try:
        done = _execute(command, cwd, timeout)
    except OSError as e:
        done = AgentRun(str(e))
    _write_log(log_path, done)
    return done


def _could_not_start(run: AgentRun) -> bool:
    return run.returncode is None and not run.timed_out


def _failed_tests(output: str) -> set[str] | None:
    _, header, summary = ANSI_COLOR.sub("", output).rpartition(PYTEST_SUMMARY_HEADER)
    totals = PYTEST_TOTALS.findall(summary)
    if not header or not totals:
        return None
    expected = sum(int(count) for count in re.findall(r"(\d+) (?:failed|errors?)\b", totals[-1]))
    found = PYTEST_FAILURE.findall(summary)
    return set(found) if len(found) == expected else None


def _compare_checks(before: AgentRun, after: AgentRun, say, minutes: float) -> tuple[str, str, str]:
    if after.timed_out:
        return "unknown", "check_timeout", say("eval.fail.check_timeout", minutes=minutes)
    if _could_not_start(after):
        return "unknown", "check_error", say("eval.fail.check_start", error=after.output)
    if after.returncode == 0:
        return "passed", "", ""
    known, found = _failed_tests(before.output), _failed_tests(after.output)
    if before.returncode == 0:
        reason = (say("eval.fail.check_new", tests=", ".join(sorted(found))) if found
                  else say("eval.fail.check_exit", code=after.returncode))
        return "failed", "check_failed", reason
    if (before.returncode, after.returncode) != (1, 1) or known is None or found is None:
        return "unknown", "check_unknown", say("eval.fail.check_unknown", before=before.returncode, after=after.returncode)
    if new := sorted(found - known):
        return "failed", "check_failed", say("eval.fail.check_new", tests=", ".join(new))
    return "passed", "", ""


def _add_worktree(root: Path, workdir: Path, base: str) -> str | None:
    added = subprocess.run(["git", "-C", str(root), "worktree", "add", "--detach", str(workdir), base],
                           check=False, capture_output=True, text=True)
    return None if added.returncode == 0 else added.stderr.strip()


def _remove_worktree(root: Path, workdir: Path) -> None:
    subprocess.run(["git", "-C", str(root), "worktree", "remove", "--force", str(workdir)],
                   check=False, capture_output=True, text=True)


def run_case(root: Path, case: EvalCase, command: list[str], language: str, runner: AgentRunner,
             timeout_minutes: float, log_path: Path, diff_path: Path, check_command: list[str] | None = None) -> Result:
    say = lambda key, **p: i18n.t(language, key, **p)  # noqa: E731
    def shown(path: Path) -> str:
        return str(path.relative_to(root)) if path.is_relative_to(root) else str(path)

    log = shown(log_path)
    timeout = timeout_minutes * 60
    status = "not_run" if check_command or case.outcome == "blocked" else "not_configured"
    checking = check_command if case.outcome != "blocked" else None

    def failed(code: str, reason: str, log: str = "") -> Result:
        return Result(case.task, case.outcome, False, reason, log, codes=[code], check=status)

    parent = Path(tempfile.mkdtemp(prefix="agentintern-eval-"))
    workdir, basedir = parent / "wt", parent / "base"
    try:
        before = None
        if checking:
            if error := _add_worktree(root, basedir, case.base):
                return failed("worktree", say("eval.fail.worktree", base=case.base, error=error))
            before = _run_check(checking, basedir, timeout, log_path.with_suffix(".check-base.log"))
            _remove_worktree(root, basedir)
            if before.timed_out:
                return failed("check_timeout", say("eval.fail.check_base_timeout", minutes=timeout_minutes))
            if _could_not_start(before):
                return failed("check_error", say("eval.fail.check_start", error=before.output))
        if error := _add_worktree(root, workdir, case.base):
            return failed("worktree", say("eval.fail.worktree", base=case.base, error=error))
        try:
            agent_run = runner([*command, agent_prompt(case, language)], workdir, timeout)
        except OSError as e:
            return failed("agent_error", say("eval.fail.agent", error=e))
        _write_log(log_path, agent_run)
        if agent_run.timed_out:
            return failed("agent_timeout", say("eval.fail.timeout", minutes=timeout_minutes), log)
        try:
            changed, diff_error = capture_diff(workdir, case.base, diff_path), None
        except DiffError as e:
            changed, diff_error = [], e
        result = judge(case, workdir, language)
        result.log = log
        result.check = status
        if diff_error:
            _reject(result, "diff_error", say("eval.fail.diff", error=diff_error))
        else:
            result.diff = shown(diff_path)
        if case.outcome != "blocked" and not diff_error:
            if not changed:
                _reject(result, "no_change", say("eval.fail.no_change"))
            elif before:
                after = _run_check(checking, workdir, timeout, log_path.with_suffix(".check.log"))
                result.check, code, reason = _compare_checks(before, after, say, timeout_minutes)
                if code:
                    _reject(result, code, reason)
        scope = path_tokens(scope_entries(case.spec))
        extra = out_of_scope(changed, scope) if scope else []
        if extra:
            _reject(result, "scope", say("eval.fail.scope", files=", ".join(extra)))
        for key, value in parse_stats(agent_run.output).items():
            setattr(result, key, value)
        result.model = parse_usage(agent_run.output)["model"]
        return result
    finally:
        _remove_worktree(root, workdir)
        _remove_worktree(root, basedir)
        shutil.rmtree(parent, ignore_errors=True)


def run(cfg: Config, files: list[Path], runner: AgentRunner | None = None) -> list[Result]:
    runner = runner or default_runner
    command = shlex.split(cfg["eval"]["agent_command"])
    check_command = shlex.split(cfg["eval"]["check_command"])
    minutes = cfg["eval"]["timeout_minutes"]
    log_dir = cfg.path("reports_dir") / reports.EVAL_RUN_DIR
    results = []
    for f in files:
        case = parse_case(f)
        results.append(run_case(cfg.root, case, command, cfg.language, runner, minutes, log_dir / f"{case.task}.log",
                                log_dir / f"{case.task}.diff", check_command))
    out = cfg.path("reports_dir") / reports.EVAL_RUN_FILE
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps([vars(r) for r in results], ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return results


def _public_value(value: str) -> str:
    return ",".join(REDACTED if re.search(r"[/\\~]", part) else part for part in value.split(","))


def public_command(command: str) -> str:
    program, *arguments = shlex.split(command)
    shown = [Path(program).name]
    flag = ""
    for token in arguments:
        if token.startswith("-"):
            flag, separator, value = token.partition("=")
            public = _public_value(value) if flag in PUBLIC_VALUE_FLAGS else REDACTED
            shown.append(f"{_public_value(flag)}={public}" if separator else _public_value(flag))
            flag = "" if separator else flag
        else:
            shown.append(_public_value(token) if flag in PUBLIC_VALUE_FLAGS else REDACTED)
            flag = ""
    return shlex.join(shown)


def record(cfg: Config, results: list[Result], now: datetime) -> Path:
    data = {
        "date": now.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "rules_version": RULES_VERSION,
        "agent_command": public_command(cfg["eval"]["agent_command"]),
        "models": sorted({_public_value(r.model) for r in results if r.model}),
        "cases": [{"task": r.task, "passed": r.passed, "failures": r.codes, "check": r.check,
                   "cost_usd": r.cost_usd, "duration_s": r.duration_s} for r in results],
    }
    folder = cfg.path("eval_dir") / RESULTS_DIR
    folder.mkdir(parents=True, exist_ok=True)
    stamp = now.strftime("%Y%m%dT%H%M%SZ")
    for attempt in itertools.count(1):
        path = folder / (f"{stamp}.json" if attempt == 1 else f"{stamp}-{attempt}.json")
        try:
            with path.open("x", encoding="utf-8") as file:
                file.write(json.dumps(data, ensure_ascii=False, indent=2) + "\n")
        except FileExistsError:
            continue
        return path
