import copy
import json

import pytest

from agentintern import reports


def test_examples_are_valid():
    assert reports.validate(copy.deepcopy(reports.BLOCKED_EXAMPLE))["category"] == "verification"
    assert reports.verdict(reports.validate(copy.deepcopy(reports.VERIFY_EXAMPLE))) == "ready"


def test_blocked_category_must_be_one_of_six():
    bad = {**reports.BLOCKED_EXAMPLE, "category": "other"}
    with pytest.raises(reports.ReportError) as e:
        reports.validate(bad)
    assert any("unknown premise" in p for p in e.value.problems)


def test_blocked_accepts_zh_tw_alias():
    d = reports.validate({**reports.BLOCKED_EXAMPLE, "category": "權限"})
    assert d["category"] == "permission"


def test_just_saying_cannot_do_is_rejected():
    with pytest.raises(reports.ReportError) as e:
        reports.validate({"kind": "blocked", "task": "#1", "stuck_at": "cannot do it"})
    assert len(e.value.problems) >= 3


def test_passed_criterion_requires_evidence():
    d = copy.deepcopy(reports.VERIFY_EXAMPLE)
    d["criteria"][0]["evidence"] = []
    with pytest.raises(reports.ReportError, match="evidence"):
        reports.validate(d)


def test_failed_criterion_requires_note_and_verdict():
    d = copy.deepcopy(reports.VERIFY_EXAMPLE)
    d["criteria"][1] = {"text": "x", "status": "fail"}
    with pytest.raises(reports.ReportError, match="note"):
        reports.validate(d)
    d["criteria"][1]["note"] = "500 error page"
    assert reports.verdict(reports.validate(d)) == "needs-work"


def test_render_contains_machine_marker(tmp_path):
    f = tmp_path / "b.json"
    f.write_text(json.dumps(reports.BLOCKED_EXAMPLE, ensure_ascii=False))
    md = reports.render(reports.load(f))
    assert "<!-- agentintern:blocked category=verification -->" in md
    assert "BLOCKED" in md


def test_cli_extract_from_pr_body(tmp_path, monkeypatch, capsys):
    import io

    from agentintern.cli import main
    body = "Summary\n\n```json verify-report\n" + json.dumps(reports.VERIFY_EXAMPLE, ensure_ascii=False) + "\n```\n"
    monkeypatch.setattr("sys.stdin", io.StringIO(body))
    assert main(["-C", str(tmp_path), "report", "extract", str(tmp_path / "r.json")]) == 0
    assert "ready" in capsys.readouterr().out
    monkeypatch.setattr("sys.stdin", io.StringIO("no report"))
    assert main(["-C", str(tmp_path), "report", "extract", str(tmp_path / "r.json")]) == 1


@pytest.mark.parametrize("body,issue,ok", [
    ("Closes #53", "53", True),
    ("fixes #53\n", "53", True),
    ("RESOLVED: #53", "53", True),
    ("Closes #5", "53", False),
    ("Closes #530", "53", False),
    ("see #53", "53", False),
    ("", "53", False),
])
def test_closes_issue(body, issue, ok):
    assert reports.closes_issue(body, issue) is ok


def test_issue_of_branch():
    assert reports.issue_of_branch("agent/53-report-gate") == "53"
    assert reports.issue_of_branch("fix/53-x") is None
    assert reports.issue_of_branch("agent/x-1") is None


def test_cli_extract_requires_closes_on_agent_branch(tmp_path, monkeypatch, capsys):
    import io

    from agentintern.cli import main
    block = "```json verify-report\n" + json.dumps(reports.VERIFY_EXAMPLE, ensure_ascii=False) + "\n```\n"
    args = ["-C", str(tmp_path), "report", "extract", str(tmp_path / "r.json"), "--branch", "agent/53-x"]
    monkeypatch.setattr("sys.stdin", io.StringIO(block))
    assert main(args) == 1
    assert "Closes #53" in capsys.readouterr().err
    monkeypatch.setattr("sys.stdin", io.StringIO("Closes #53\n\n" + block))
    assert main(args) == 0
    monkeypatch.setattr("sys.stdin", io.StringIO(block))
    assert main(args[:-2] + ["--branch", "fix/x"]) == 0


ISSUE_BODY = "### Goal\nx\n\n### Acceptance criteria\n- prints `json` output\n- returns exit code 0\n\n### Scope\n- src/a.py\n"
NUMSTAT = "10\t2\tsrc/a.py\x003\t0\tsrc/auth/login.py\x00-\t-\timg.png\x00"


def test_draft_matches_numstat_and_flags_sensitive_paths():
    d = reports.draft("12", ISSUE_BODY, NUMSTAT, ["**/auth/**"])
    assert d["change"] == {"files": 3, "additions": 13, "deletions": 2, "sensitive_paths": ["src/auth/login.py"]}
    assert d["risk"] == "high"
    assert [c["status"] for c in d["criteria"]] == ["skip", "skip"]
    assert d["criteria"][0]["note"] == "to be verified"


def test_draft_unverified_note_follows_language():
    d = reports.draft("12", ISSUE_BODY, NUMSTAT, [], language="zh-TW")
    assert d["criteria"][0]["note"] == "待驗證"


def test_git_numstat_returns_raw_non_ascii_paths(tmp_path):
    import subprocess

    def git(*args):
        subprocess.run(["git", "-C", str(tmp_path), "-c", "user.name=t", "-c", "user.email=t@t", *args],
                       check=True, capture_output=True)

    git("init", "-q", "-b", "main")
    git("commit", "-q", "--allow-empty", "-m", "base")
    git("checkout", "-q", "-b", "pr")
    (tmp_path / "auth").mkdir()
    (tmp_path / "auth" / "登入.py").write_text("x\n")
    git("add", ".")
    git("commit", "-q", "-m", "change")
    paths, _, _ = reports.parse_numstat(reports.git_numstat(tmp_path, "main"))
    assert paths == ["auth/登入.py"]
    d = reports.draft("1", ISSUE_BODY, reports.git_numstat(tmp_path, "main"), ["**/auth/**"])
    assert d["risk"] == "high"


def test_draft_low_and_medium_risk():
    assert reports.draft("1", ISSUE_BODY, "1\t1\ta.py\x00", [])["risk"] == "low"
    many = "".join(f"1\t0\tf{i}.py\x00" for i in range(6))
    assert reports.draft("1", ISSUE_BODY, many, [])["risk"] == "medium"


def test_draft_regression_from_junit():
    xml = '<testsuites><testsuite tests="10" failures="1" errors="1" skipped="1"/></testsuites>'
    d = reports.draft("1", ISSUE_BODY, "1\t1\ta.py\x00", [], xml)
    assert d["regression"] == {"passed": 7, "total": 10}
    single = '<testsuite tests="4" failures="0" errors="0" skipped="0"/>'
    assert reports.draft("1", ISSUE_BODY, "", [], single)["regression"] == {"passed": 4, "total": 4}


def test_draft_cli_prints_valid_report(repo, cfg, alm, monkeypatch, capsys):
    import subprocess

    from agentintern import cli
    from agentintern.cli import report as report_cmd

    t = alm.create("t", ISSUE_BODY)
    git = ["git", "-C", str(repo)]
    subprocess.run([*git, "checkout", "-q", "-b", "feat"], check=True)
    (repo / "a.py").write_text("x\ny\n")
    subprocess.run([*git, "add", "."], check=True)
    subprocess.run([*git, "-c", "user.email=t@t", "-c", "user.name=t", "commit", "-q", "-m", "c"], check=True)
    monkeypatch.setattr(report_cmd, "get_alm", lambda _cfg: alm)
    assert cli.main(["-C", str(repo), "report", "draft", "--task", t.id, "--base", "main"]) == 0
    data = reports.validate(json.loads(capsys.readouterr().out))
    assert data["change"]["files"] >= 1 and data["change"]["additions"] >= 2
