import copy
import json

import pytest

from agentintern import config, reports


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


def _write_example_tests(root):
    (root / "tests").mkdir()
    (root / "tests" / "test_audit.py").write_text("def test_json():\n    pass\n\n\ndef test_empty():\n    pass\n")


def test_cli_extract_from_pr_body(tmp_path, monkeypatch, capsys):
    import io

    from agentintern.cli import main
    _write_example_tests(tmp_path)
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
    _write_example_tests(tmp_path)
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


def test_draft_flags_a_changed_lockfile_by_default(repo):
    numstat = "3\t0\tsrc/a.js\x009\t0\tweb/pnpm-lock.yaml\x00"
    d = reports.draft("12", ISSUE_BODY, numstat, config.load(repo)["risk"]["high_paths"])
    assert d["change"]["sensitive_paths"] == ["web/pnpm-lock.yaml"]
    assert d["risk"] == "high"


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


def _repo_with_tests(tmp_path):
    (tmp_path / "tests").mkdir()
    (tmp_path / "tests" / "test_x.py").write_text(
        "def test_y():\n    pass\n\n\nasync def test_async():\n    pass\n\n\n"
        "class TestBox:\n    def test_in_class(self):\n        pass\n\n\ndef test_中文():\n    pass\n",
        encoding="utf-8",
    )
    (tmp_path / "tests" / "test_scopes.py").write_text(
        "import sys\nfrom helpers import TestShared, test_shared\n\n\n"
        "class TestChild(TestBase):\n    pass\n\n\n"
        "class TestPlain(object):\n    class TestInner:\n        def test_deep(self):\n            pass\n\n\n"
        "if sys.platform:\n    def test_conditional():\n        pass\n",
        encoding="utf-8",
    )
    (tmp_path / "tests" / "test_star.py").write_text("from helpers import *\n", encoding="utf-8")
    (tmp_path / "tests" / "資料v2").mkdir()
    (tmp_path / "tests" / "資料v2" / "test_z.py").write_text("def test_z():\n    pass\n", encoding="utf-8")
    return tmp_path


def _report_with_evidence(evidence, status="pass"):
    d = copy.deepcopy(reports.VERIFY_EXAMPLE)
    d["criteria"] = [{"text": "x", "status": status, "note": "n", "evidence": evidence}]
    return d


@pytest.mark.parametrize("evidence", ["trust me", {"test": "x"}, 3, None])
@pytest.mark.parametrize("status", ["pass", "fail", "skip"])
def test_evidence_that_is_not_a_list_is_rejected(evidence, status):
    with pytest.raises(reports.ReportError) as e:
        reports.validate(_report_with_evidence(evidence, status))
    assert "criteria[0].evidence must be a list" in e.value.problems


@pytest.mark.parametrize("evidence,missing", [
    ("tests/test_nope.py::test_nope", "tests/test_nope.py::test_nope"),
    ("tests/test_x.py::test_nope", "tests/test_x.py::test_nope"),
    ("tests/test_x.py::TestNope::test_y", "tests/test_x.py::TestNope::test_y"),
    ("tests/test_x.py::TestBox::test_nope[1]", "tests/test_x.py::TestBox::test_nope"),
    ("tests/test_nope.py", "tests/test_nope.py"),
    ("ran `tests/test_x.py::test_yy`, all green", "tests/test_x.py::test_yy"),
    ("ran tests/test_x.py::test_y and tests/test_nope.py.", "tests/test_nope.py"),
    ("見tests/test_nope.py的結果", "tests/test_nope.py"),
    ("tests/test_x.py和tests/test_nope.py都過", "tests/test_nope.py"),
    ("see https://example.com/a and tests/test_nope.py", "tests/test_nope.py"),
    ("test_nope.py::test_y", "test_nope.py::test_y"),
    ("src/nope.py::helper", "src/nope.py::helper"),
    ("AC2的tests/test_nope.py", "tests/test_nope.py"),
    ("tests/test_x.py::test_nope和tests/test_x.py::test_y都過", "tests/test_x.py::test_nope"),
    ("tests/test_x.py::test_y和tests/test_x.py::test_nope都過", "tests/test_x.py::test_nope都過"),
    ("tests/test_x.py::test_y和test_nope.py::test_y", "test_nope.py::test_y"),
    ("tests/test_x.py::TestBox::test_y", "tests/test_x.py::TestBox::test_y"),
    ("tests/test_x.py::test_in_class", "tests/test_x.py::test_in_class"),
    ("tests/test_scopes.py::TestPlain::test_nope", "tests/test_scopes.py::TestPlain::test_nope"),
    ("tests/test_scopes.py::TestPlain::test_deep", "tests/test_scopes.py::TestPlain::test_deep"),
    ("tests/test_scopes.py::test_nope", "tests/test_scopes.py::test_nope"),
])
def test_evidence_naming_a_missing_test_is_rejected(tmp_path, evidence, missing):
    with pytest.raises(reports.ReportError) as e:
        reports.validate(_report_with_evidence([evidence]), root=_repo_with_tests(tmp_path))
    assert e.value.problems == [f"criteria[0].evidence names a test that does not exist: {missing}"]


@pytest.mark.parametrize("evidence", [
    "tests/test_x.py::test_y",
    "tests/test_x.py::test_async",
    "tests/test_x.py::TestBox",
    "tests/test_x.py::TestBox::test_in_class",
    "tests/test_x.py::test_中文",
    "tests/test_x.py::test_y[case one-tests/fixtures/nope.py]",
    "tests/test_x.py::test_y通過",
    "見tests/test_x.py::test_y。",
    "tests/test_x.py:12 and ./tests/test_x.py",
    "git show origin/main:tests/test_x.py",
    "https://github.com/o/r/blob/main/tests/test_nope.py",
    "trust me",
    "pytest -q: 42 passed; src/nope.py changed; tests/test_*.py",
    "pkg/x_test.go::TestNope",
    "artifacts/shot.png",
    "tests/test_x.py::test_y和tests/test_x.py::test_async都過",
    "tests/test_x.py::test_中文和tests/test_x.py::TestBox::test_in_class",
    "AC1的測試在tests/test_x.py::test_y",
    "pytest跑tests/test_x.py::test_y",
    "AC2的tests/test_x.py",
    "跑tests/資料v2/test_z.py::test_z",
    "tests/test_scopes.py::TestPlain::TestInner::test_deep",
    "tests/test_scopes.py::test_conditional",
    "tests/test_scopes.py::TestChild::test_inherited",
    "tests/test_scopes.py::test_shared",
    "tests/test_scopes.py::TestShared::test_anything",
    "tests/test_star.py::test_from_star",
])
def test_evidence_that_names_nothing_missing_is_accepted(tmp_path, evidence):
    reports.validate(_report_with_evidence([evidence]), root=_repo_with_tests(tmp_path))


def test_missing_test_message_follows_language(tmp_path):
    with pytest.raises(reports.ReportError, match="不存在.*tests/test_nope.py"):
        reports.validate(_report_with_evidence(["tests/test_nope.py"]), "zh-TW", tmp_path)


def test_cli_validate_rejects_missing_test_but_render_does_not(tmp_path, capsys):
    from agentintern.cli import main

    _repo_with_tests(tmp_path)
    (tmp_path / ".agentintern").mkdir()
    f = tmp_path / "v.json"
    f.write_text(json.dumps(_report_with_evidence(["tests/test_x.py::test_nope"])))
    assert main(["-C", str(tmp_path), "report", "validate", str(f)]) == 1
    assert "tests/test_x.py::test_nope" in capsys.readouterr().err
    assert main(["-C", str(tmp_path), "report", "render", str(f)]) == 0
    f.write_text(json.dumps(_report_with_evidence(["tests/test_x.py::test_y"])))
    assert main(["-C", str(tmp_path), "report", "validate", str(f)]) == 0


def test_cli_extract_gate_rejects_missing_test(tmp_path, monkeypatch, capsys):
    import io

    from agentintern.cli import main

    _repo_with_tests(tmp_path)
    block = "```json verify-report\n" + json.dumps(_report_with_evidence(["tests/test_nope.py::test_nope"])) + "\n```\n"
    monkeypatch.setattr("sys.stdin", io.StringIO(block))
    assert main(["-C", str(tmp_path), "report", "extract", str(tmp_path / "r.json")]) == 1
    assert "tests/test_nope.py::test_nope" in capsys.readouterr().err


def _fenced(report: dict) -> str:
    return "```json verify-report\n" + json.dumps(report) + "\n```\n"


def _run_check(root, monkeypatch, capsys, action: str, report: dict, *flags: str) -> tuple[int, str]:
    import io

    from agentintern.cli import main

    saved = root / "v.json"
    saved.write_text(json.dumps(report))
    monkeypatch.setattr("sys.stdin", io.StringIO(_fenced(report)))
    code = main(["-C", str(root), "report", action, str(saved), *flags])
    return code, capsys.readouterr().err


@pytest.mark.parametrize("action", ["extract", "validate"])
def test_no_checkout_skips_only_the_missing_test_check(tmp_path, monkeypatch, capsys, action):
    report = _report_with_evidence(["tests/test_nope.py::test_nope"])
    report["risk"] = "huge"
    (tmp_path / ".agentintern").mkdir()
    code, without_flag = _run_check(tmp_path, monkeypatch, capsys, action, report)
    assert code == 1
    assert without_flag == (f"✖ {tmp_path / 'v.json'}\n"
                            "   - criteria[0].evidence names a test that does not exist: tests/test_nope.py::test_nope\n"
                            "   - risk must be low/medium/high\n")
    code, with_flag = _run_check(tmp_path, monkeypatch, capsys, action, report, "--no-checkout")
    assert code == 1
    assert with_flag == f"✖ {tmp_path / 'v.json'}\n   - risk must be low/medium/high\n"
    report["risk"] = "low"
    assert _run_check(tmp_path, monkeypatch, capsys, action, report, "--no-checkout") == (0, "")
    assert _run_check(tmp_path, monkeypatch, capsys, action, report)[0] == 1


def test_no_checkout_still_requires_closes_on_an_agent_branch(tmp_path, monkeypatch, capsys):
    report = _report_with_evidence(["tests/test_nope.py"])
    code, err = _run_check(tmp_path, monkeypatch, capsys, "extract", report, "--branch", "agent/53-x", "--no-checkout")
    assert code == 1
    assert "Closes #53" in err
