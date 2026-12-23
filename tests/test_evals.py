import json
import os
import subprocess

import pytest

from agentintern import evals, markers, reports
from agentintern.cli import main

BODY = "## Goal\nx\n\n## Acceptance criteria\n- prints a stage field\n- exits 0\n\n## Scope\n- src/a.py\n"


def _git(root, *args, date=None):
    env = {"GIT_COMMITTER_DATE": date, "GIT_AUTHOR_DATE": date} if date else {}
    subprocess.run(["git", "-C", str(root), "-c", "user.email=t@t", "-c", "user.name=t", *args],
                   check=True, capture_output=True, env={**os.environ, **env})


@pytest.fixture
def history(repo):
    _git(repo, "commit", "--allow-empty", "-m", "old", date="2020-01-01T00:00:00Z")
    old = subprocess.run(["git", "-C", str(repo), "rev-parse", "HEAD"], check=True, capture_output=True, text=True).stdout.strip()
    _git(repo, "commit", "--allow-empty", "-m", "future", date="2099-01-01T00:00:00Z")
    _git(repo, "update-ref", "refs/remotes/origin/main", "HEAD")
    return old


def _task(alm, *comments):
    t = alm.create("Add stage", BODY)
    for c in comments:
        alm.comment(t.id, c)
    return t


ROUTINE = markers.marker("classify", verdict="routine", risk="low")


def _case(repo, t):
    return (repo / "evals" / f"{t.id}.md").read_text()


def test_accepted_task_writes_case(cfg, alm, repo, history):
    t = _task(alm, ROUTINE, markers.marker("accept"))
    assert main(["-C", str(repo), "eval", "capture", t.id]) == 0
    text = _case(repo, t)
    assert f'source: "#{t.id}"' in text and "outcome: accepted" in text and f"base: {history}" in text
    assert f"## Spec\n{BODY.strip()}" in text
    assert "prints a stage field" in text and "exits 0" in text


def test_rework_outcome(cfg, alm, repo, history):
    t = _task(alm, ROUTINE, markers.marker("rework"), markers.marker("accept"))
    main(["-C", str(repo), "eval", "capture", t.id])
    assert "outcome: rework" in _case(repo, t)


def test_blocked_outcome_records_category(cfg, alm, repo, history):
    t = _task(alm, markers.marker("pull"), markers.marker("blocked", category="verification"))
    main(["-C", str(repo), "eval", "capture", t.id])
    text = _case(repo, t)
    assert "outcome: blocked" in text and "expected_category: verification" in text


def test_unfinished_task_fails_without_writing(cfg, alm, repo, history, capsys):
    t = _task(alm, ROUTINE, markers.marker("verify", verdict="pass", risk="low"))
    assert main(["-C", str(repo), "eval", "capture", t.id]) == 1
    assert "not finished" in capsys.readouterr().err
    assert not (repo / "evals" / f"{t.id}.md").exists()


def test_existing_case_needs_force(cfg, alm, repo, history, capsys):
    t = _task(alm, ROUTINE, markers.marker("accept"))
    main(["-C", str(repo), "eval", "capture", t.id])
    (repo / "evals" / f"{t.id}.md").write_text("edited")
    assert main(["-C", str(repo), "eval", "capture", t.id]) == 1
    assert _case(repo, t) == "edited"
    assert main(["-C", str(repo), "eval", "capture", t.id, "--force"]) == 0
    assert _case(repo, t) != "edited"


def test_missing_dispatch_signal_fails(cfg, alm, repo, history):
    t = _task(alm, markers.marker("accept"))
    with pytest.raises(RuntimeError, match="dispatch signal"):
        evals.capture(alm, cfg, t.id)


def test_zh_tw_expected_text(cfg, alm, repo, history):
    t = _task(alm, ROUTINE, markers.marker("accept"))
    main(["-C", str(repo), "--language", "zh-TW", "eval", "capture", t.id])
    assert "驗證報告有一條對應的 criterion" in _case(repo, t)


def _write_case(repo, task, outcome, base, expected=(), category=""):
    front = f'source: "#{task}"\noutcome: {outcome}\nbase: {base}\n' + (f"expected_category: {category}\n" if category else "")
    lines = [f"- the verify report has a criterion matching: {e}" for e in expected]
    (repo / "evals").mkdir(exist_ok=True)
    (repo / "evals" / f"{task}.md").write_text(f"---\n{front}---\n## Spec\nDo the thing\n\n## Expected\n" + "\n".join(lines) + "\n")


def _verify(*crits):
    return {"kind": "verify", "task": "1", "risk": "low", "change": {"files": 1},
            "criteria": [{"text": t, "status": s, "evidence": ["e"], "note": "n"} for t, s in crits]}


def _fake_agent(report_name, data, calls):
    def runner(command, cwd, timeout):
        calls.append((command, cwd))
        out = cwd / ".agentintern" / "out"
        out.mkdir(parents=True)
        if data is not None:
            (out / report_name).write_text(json.dumps(data))
        return evals.AgentRun("agent said hi\n")
    return runner


def test_run_requires_selection(cfg, repo, capsys):
    assert main(["-C", str(repo), "eval", "run"]) == 1
    assert "--case" in capsys.readouterr().err


def test_run_passing_case_and_cleans_worktree(cfg, repo, history):
    _write_case(repo, "7", "accepted", history, ["prints a stage field"])
    calls = []
    results = evals.run(cfg, evals.select_cases(repo / "evals", ["7"], None),
                        _fake_agent("verify.json", _verify(("Prints a stage field", "pass")), calls))
    assert [(r.task, r.passed) for r in results] == [("7", True)]
    command, cwd = calls[0]
    assert command[0] == "claude" and "-p" in command and "Do the thing" in command[-1]
    assert "verify.json" in command[-1] and "blocked.json" in command[-1]
    assert not cwd.exists()
    listing = subprocess.run(["git", "-C", str(repo), "worktree", "list"], check=False, capture_output=True, text=True).stdout
    assert len(listing.strip().splitlines()) == 1
    saved = json.loads((repo / ".agentintern/out/eval-run.json").read_text())
    assert saved[0]["task"] == "7" and saved[0]["passed"] is True


def test_run_fails_on_unmet_criterion_and_missing_report(cfg, repo, history):
    _write_case(repo, "7", "accepted", history, ["prints a stage field"])
    _write_case(repo, "8", "accepted", history, ["exits 0"])
    files = evals.select_cases(repo / "evals", ["7", "8"], None)
    bad = evals.run(cfg, files[:1], _fake_agent("verify.json", _verify(("prints a stage field", "fail")), []))
    assert not bad[0].passed and "prints a stage field" in bad[0].reason
    none = evals.run(cfg, files[1:], _fake_agent("verify.json", None, []))
    assert not none[0].passed and "verify.json" in none[0].reason


def test_short_or_empty_criterion_text_does_not_cover(cfg, repo, history):
    _write_case(repo, "7", "accepted", history, ["prints a stage field"])
    files = evals.select_cases(repo / "evals", ["7"], None)
    for text in ("", "stage", "prints"):
        result = evals.run(cfg, files, _fake_agent("verify.json", _verify((text, "pass")), []))
        assert not result[0].passed


def test_default_agent_command_accepts_edits(cfg):
    assert "--permission-mode acceptEdits" in cfg["eval"]["agent_command"]


def test_default_agent_command_restricts_and_pins_model(cfg):
    import shlex
    command = shlex.split(cfg["eval"]["agent_command"])
    denied = command[command.index("--disallowedTools") + 1]
    for banned in ("Bash(gh:*)", "Bash(git push:*)", "Bash(agentintern report post:*)"):
        assert banned in denied.split(",")
    assert command[command.index("--model") + 1] == "claude-sonnet-5-5"
    assert command[command.index("--output-format") + 1] == "json"


def test_default_agent_command_ends_with_plain_option(cfg):
    import shlex
    command = shlex.split(cfg["eval"]["agent_command"])
    assert command.index("--disallowedTools") == 1
    assert command[-2].startswith("-")
    assert not command[-1].startswith("-")
    assert command[command.index("--disallowedTools") + 2].startswith("-")


def test_prompt_says_eval_rerun_in_every_language():
    case = evals.EvalCase("1", "accepted", "b", "spec", [])
    assert "eval 重跑" in evals.agent_prompt(case, "zh-TW")
    assert "eval re-run" in evals.agent_prompt(case, "en")


@pytest.mark.parametrize("language", ["en", "zh-TW"])
def test_prompt_carries_issue_number(language):
    case = evals.EvalCase("47", "accepted", "b", "spec", [])
    assert "#47" in evals.agent_prompt(case, language)


def test_agent_receives_issue_number_as_last_argument(cfg, repo, history):
    _write_case(repo, "7", "accepted", history, ["prints a stage field"])
    commands = []

    def runner(command, cwd, timeout):
        commands.append(command)
        return _json_agent("")(command, cwd, timeout)

    evals.run(cfg, evals.select_cases(repo / "evals", ["7"], None), runner)
    assert "#7" in commands[0][-1]


def _json_agent(output, calls=None):
    def runner(command, cwd, timeout):
        out = cwd / ".agentintern" / "out"
        out.mkdir(parents=True)
        (out / "verify.json").write_text(json.dumps(_verify(("prints a stage field", "pass"))))
        return evals.AgentRun(output)
    return runner


def test_json_log_adds_stats(cfg, repo, history):
    _write_case(repo, "7", "accepted", history, ["prints a stage field"])
    files = evals.select_cases(repo / "evals", ["7"], None)
    log = json.dumps({"duration_ms": 12345, "num_turns": 4, "total_cost_usd": 0.5})
    r = evals.run(cfg, files, _json_agent(log))[0]
    assert (r.duration_s, r.turns, r.cost_usd) == (12.3, 4, 0.5)
    saved = json.loads((repo / ".agentintern/out/eval-run.json").read_text())
    assert saved[0]["turns"] == 4 and saved[0]["cost_usd"] == 0.5


def test_non_json_log_gives_null_stats(cfg, repo, history):
    _write_case(repo, "7", "accepted", history, ["prints a stage field"])
    files = evals.select_cases(repo / "evals", ["7"], None)
    r = evals.run(cfg, files, _json_agent("plain text"))[0]
    assert r.passed and (r.duration_s, r.turns, r.cost_usd) == (None, None, None)
    saved = json.loads((repo / ".agentintern/out/eval-run.json").read_text())
    assert saved[0]["duration_s"] is None and "cost_usd" in saved[0]


def test_cli_line_shows_duration_and_cost(cfg, repo, history, capsys, monkeypatch):
    _write_case(repo, "7", "accepted", history, ["prints a stage field"])
    log = json.dumps({"duration_ms": 2000, "num_turns": 1, "total_cost_usd": 0.25})
    monkeypatch.setattr(evals, "default_runner", _json_agent(log))
    assert main(["-C", str(repo), "eval", "run", "--all"]) == 0
    assert "2s · $0.25" in capsys.readouterr().out


def test_run_blocked_category(cfg, repo, history):
    _write_case(repo, "9", "blocked", history, category="verification")
    blocked = {"kind": "blocked", "task": "9", "category": "verification", "stuck_at": "x",
               "tried": [{"step": "a", "result": "b"}], "needs": "n", "next_step": "s"}
    files = evals.select_cases(repo / "evals", ["9"], None)
    assert evals.run(cfg, files, _fake_agent("blocked.json", blocked, []))[0].passed
    blocked["category"] = "knowledge"
    assert not evals.run(cfg, files, _fake_agent("blocked.json", blocked, []))[0].passed


def test_run_cli_exit_code_and_output(cfg, repo, history, capsys, monkeypatch):
    _write_case(repo, "7", "accepted", history, ["x"])
    calls = []
    monkeypatch.setattr(evals, "default_runner", _fake_agent("verify.json", None, calls))
    assert main(["-C", str(repo), "eval", "run", "--all"]) == 1
    assert len(calls) == 1
    line = capsys.readouterr().out.strip()
    assert line.startswith("#7") and "accepted" in line and "fail" in line


def test_run_limit_and_missing_case(cfg, repo, history):
    for n in ("1", "2", "3"):
        _write_case(repo, n, "accepted", history, ["x"])
    assert len(evals.select_cases(repo / "evals", [], 2)) == 2
    with pytest.raises(FileNotFoundError):
        evals.select_cases(repo / "evals", ["99"], None)


def test_default_timeout_is_30_minutes(cfg):
    assert cfg["eval"]["timeout_minutes"] == 30


def test_run_writes_log_and_links_it(cfg, repo, history):
    _write_case(repo, "7", "accepted", history, ["prints a stage field"])
    files = evals.select_cases(repo / "evals", ["7"], None)
    evals.run(cfg, files, _fake_agent("verify.json", _verify(("prints a stage field", "pass")), []))
    saved = json.loads((repo / ".agentintern/out/eval-run.json").read_text())
    assert saved[0]["log"] == ".agentintern/out/eval-run/7.log"
    assert (repo / saved[0]["log"]).read_text() == "agent said hi\n"


def test_timeout_fails_case_and_keeps_partial_log(cfg, repo, history):
    _write_case(repo, "7", "accepted", history, ["x"])
    seen = []

    def runner(command, cwd, timeout):
        seen.append(timeout)
        return evals.AgentRun("partial", timed_out=True)

    cfg.data["eval"]["timeout_minutes"] = 2
    result = evals.run(cfg, evals.select_cases(repo / "evals", ["7"], None), runner)[0]
    assert seen == [120]
    assert not result.passed and "2" in result.reason and "timed out" in result.reason
    assert (repo / result.log).read_text() == "partial"


def test_default_runner_terminates_on_timeout(tmp_path):
    run = evals.default_runner(["python3", "-c", "import time; print('hi', flush=True); time.sleep(30)"], tmp_path, 1)
    assert run.timed_out and "hi" in run.output


def test_default_runner_captures_stdout_and_stderr(tmp_path):
    run = evals.default_runner(["python3", "-c", "import sys; print('o'); print('e', file=sys.stderr)"], tmp_path, 30)
    assert not run.timed_out and "o" in run.output and "e" in run.output


def test_find_reports_ignores_eval_run_dir(tmp_path):
    (tmp_path / "eval-run").mkdir()
    (tmp_path / "eval-run" / "7.json").write_text("{}")
    (tmp_path / "eval-run.json").write_text("[]")
    (tmp_path / "verify.json").write_text("{}")
    assert [p.name for p in reports.find_reports(tmp_path)] == ["verify.json"]


def _edit_agent(files, report=None):
    def runner(command, cwd, timeout):
        out = cwd / ".agentintern" / "out"
        out.mkdir(parents=True)
        (out / "verify.json").write_text(json.dumps(report or _verify(("prints a stage field", "pass"))))
        for name, text in files.items():
            (cwd / name).parent.mkdir(parents=True, exist_ok=True)
            (cwd / name).write_text(text)
        return evals.AgentRun("")
    return runner


def _case_with_spec(repo, history, spec):
    _write_case(repo, "7", "accepted", history, ["prints a stage field"])
    path = repo / "evals" / "7.md"
    path.write_text(path.read_text().replace("Do the thing", spec))
    return evals.select_cases(repo / "evals", ["7"], None)


def test_diff_saved_with_uncommitted_and_new_files_without_reports(cfg, repo, history):
    files = _case_with_spec(repo, history, "Do the thing")
    result = evals.run(cfg, files, _edit_agent({"new.txt": "hello\n"}))[0]
    assert result.passed and result.diff == ".agentintern/out/eval-run/7.diff"
    text = (repo / result.diff).read_text()
    assert "new.txt" in text and "hello" in text and "verify.json" not in text
    assert json.loads((repo / ".agentintern/out/eval-run.json").read_text())[0]["diff"] == result.diff


def test_scope_violation_fails_and_lists_files(cfg, repo, history):
    spec = "Do the thing\n\n### Scope\n- src/a.py\n- tests/\n- docs/*.md\n"
    files = _case_with_spec(repo, history, spec)
    ok = evals.run(cfg, files, _edit_agent({"src/a.py": "x", "tests/t/x.py": "x", "docs/a.md": "x"}))[0]
    assert ok.passed
    bad = evals.run(cfg, files, _edit_agent({"src/a.py": "x", "weekly/W50.md": "x", "src/b.py": "x"}))[0]
    assert not bad.passed and "weekly/W50.md" in bad.reason and "src/b.py" in bad.reason
    assert "src/a.py" not in bad.reason


def test_no_scope_section_skips_check(cfg, repo, history):
    files = _case_with_spec(repo, history, "Do the thing")
    assert evals.run(cfg, files, _edit_agent({"anything.txt": "x"}))[0].passed


def test_scope_heading_level_two_is_checked(cfg, repo, history):
    files = _case_with_spec(repo, history, "Do the thing\n\n## Scope\n- src/a.py\n")
    bad = evals.run(cfg, files, _edit_agent({"src/b.py": "x"}))[0]
    assert not bad.passed and "src/b.py" in bad.reason


def test_scope_line_with_ideographic_comma_separated_paths(cfg, repo, history):
    files = _case_with_spec(repo, history, "Do the thing\n\n### Scope\ndocs/a.md、tests/\n")
    assert evals.run(cfg, files, _edit_agent({"tests/x.py": "x", "docs/a.md": "x"}))[0].passed
    bad = evals.run(cfg, files, _edit_agent({"src/b.py": "x"}))[0]
    assert not bad.passed and "src/b.py" in bad.reason
