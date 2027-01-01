import json
import os
import subprocess
import sys
from datetime import UTC
from pathlib import Path

import pytest

from agentintern import audit, config, scaffold
from agentintern.cli import main

ROOT = Path(__file__).resolve().parents[1]


def test_empty_repo_is_s0(cfg):
    r = audit.run(cfg)
    assert r.stage == "S0"
    assert "knowledge" in r.weakest


def test_s1_needs_architecture_section(cfg):
    (cfg.root / "CLAUDE.md").write_text("# x\n\n## Architecture\n\nlayering\n")
    assert audit.run(cfg).stage == "S1"


def test_s2_requirements(cfg):
    root = cfg.root
    (root / "CLAUDE.md").write_text("# x\n## Architecture\n- a\n## Build\n`pip install -e .`\n## Test\n`pytest`\n")
    (root / "scripts").mkdir()
    (root / "scripts/dev-up.sh").write_text("#!/bin/sh\n")
    (root / ".worktreeinclude").write_text(".env\n")
    (root / "tests").mkdir()
    (root / "tests/test_x.py").write_text("")
    (root / ".claude").mkdir()
    (root / ".claude/settings.json").write_text(json.dumps({"permissions": {"allow": ["Bash(pytest*)"]}}))
    r = audit.run(cfg)
    assert r.stage == "S2"
    assert "verification" in r.weakest


def test_warn_blocks_stage_only_when_asked(cfg):
    (cfg.root / "CLAUDE.md").write_text("# project\njust one line\n")
    assert audit.run(cfg).stage == "S1"
    assert audit.run(cfg, warn_blocks_stage=True).stage == "S0"


def test_init_scaffold_does_not_overwrite_and_reaches_s1(repo):
    written = scaffold.init(repo).written
    assert "CLAUDE.md" in written and ".gitignore" in written
    assert scaffold.init(repo).written == []
    assert audit.run(config.load(repo)).stage == "S1"


def test_json_output_has_stage(cfg, capsys):
    assert main(["-C", str(cfg.root), "audit", "--json"]) == 0
    data = json.loads(capsys.readouterr().out)
    assert data["stage"] == "S0" and data["gaps"]


def test_min_stage_gate(cfg):
    assert main(["-C", str(cfg.root), "audit", "--min-stage", "S2"]) == 1


def test_dogfood_this_repo_meets_min_stage():
    cfg = config.load(ROOT)
    r = audit.run(cfg)
    from agentintern.premises import stage_index
    assert stage_index(r.stage) >= stage_index(cfg["project"]["min_stage"]), r.to_markdown()


def _ci_workflow(cfg):
    (cfg.root / ".github/workflows").mkdir(parents=True)
    (cfg.root / ".github/workflows/ci.yml").write_text("on: pull_request\njobs:\n  t:\n    steps:\n      - run: pytest\n")


def _check(r, cid):
    return next(c for c in r.checks if c.id == cid)


def test_evidence_reports_latest_ci_run(cfg):
    _ci_workflow(cfg)
    runs = [{"conclusion": "success", "url": "https://x/runs/9", "status": "completed"}]
    r = audit.run(cfg, evidence=lambda args: json.dumps(runs))
    c = _check(r, "verify.ci")
    assert c.status == audit.PASS
    assert "success" in c.evidence and "https://x/runs/9" in c.evidence


def test_evidence_warns_when_last_five_ci_runs_failed(cfg):
    _ci_workflow(cfg)
    runs = [{"conclusion": "failure", "url": f"https://x/runs/{i}", "status": "completed"} for i in range(5)]
    r = audit.run(cfg, evidence=lambda args: json.dumps(runs))
    assert _check(r, "verify.ci").status == audit.WARN


def test_evidence_survives_gh_failure(cfg):
    _ci_workflow(cfg)

    def broken(args):
        raise RuntimeError("no gh")

    c = _check(audit.run(cfg, evidence=broken), "verify.ci")
    assert c.status == audit.PASS and "no gh" in c.evidence


def test_without_evidence_output_is_unchanged(cfg):
    _ci_workflow(cfg)
    assert "latest ci run" not in _check(audit.run(cfg), "verify.ci").evidence


def test_every_check_has_a_hint(cfg):
    from agentintern import i18n
    for lang in i18n.CATALOGS:
        for cid, *_ in audit.CHECKS:
            assert i18n.t(lang, f"check.{cid}.hint").strip()


def test_gap_list_uses_per_check_hint(cfg):
    md = audit.run(cfg).to_markdown()
    row = next(line for line in md.splitlines() if "regression eval set" in line and "→" in line)
    assert "evals/" in row


def test_json_checks_have_hint(cfg, capsys):
    data = audit.run(cfg).to_dict()
    assert all(c["hint"] for c in data["checks"])


def _now():
    from datetime import datetime
    return datetime.now(UTC)


def _iso(hours_ago):
    from datetime import timedelta
    return (_now() - timedelta(hours=hours_ago)).strftime("%Y-%m-%dT%H:%M:%SZ")


def _fake_gh(issues=(), ops_runs=(), weekly_run_ids=(), prs=()):
    def runner(args):
        if args[0] == "pr":
            return json.dumps(list(prs))
        if args[0] == "issue":
            return json.dumps(list(issues))
        if args[0] == "api":
            return "".join(json.dumps(c) + "\n" for i in issues for c in _rest_comments(i))
        if args[:2] == ["run", "list"]:
            return json.dumps(list(ops_runs))
        if args[:2] == ["run", "view"]:
            ok = int(args[2]) in weekly_run_ids
            return json.dumps({"jobs": [{"steps": [{"name": "weekly metrics", "conclusion": "success" if ok else "skipped"}]}]})
        raise AssertionError(args)
    return runner


def _rest_comments(issue):
    return [{"id": n, "body": c["body"], "created_at": c["createdAt"], "author_association": "OWNER",
             "user": {"login": "boss", "type": "User"},
             "issue_url": f"https://api.github.com/repos/o/r/issues/{issue['number']}"}
            for n, c in enumerate(issue["comments"], 1)]


def _all_configured(cfg):
    from agentintern.audit.model import PASS, Check
    from agentintern.premises import Premise
    return [Check(cid, Premise.FEEDBACK, "S4", cid, PASS, "cfg") for cid in ("feedback.ci", "feedback.stuck", "scale.metrics")]


def _apply(cfg, runner):
    from agentintern.audit import evidence
    checks = _all_configured(cfg)
    evidence.apply_execution_records(checks, cfg, runner)
    return {c.id: c for c in checks}


ISSUE_RETRY_THEN_VERIFY = {"number": 1, "url": "https://x/issues/1", "comments": [
    {"body": "<!-- agentintern:ci-retry run=9 -->", "createdAt": "2026-12-15T01:00:00Z"},
    {"body": "<!-- agentintern:verify -->", "createdAt": "2026-12-15T02:00:00Z"},
]}


def test_execution_records_pass_when_all_present(cfg):
    run = {"databaseId": 7, "createdAt": _iso(1), "url": "https://x/runs/7", "event": "schedule"}
    checks = _apply(cfg, _fake_gh([ISSUE_RETRY_THEN_VERIFY], [run], {7}))
    assert all(c.status == audit.PASS for c in checks.values())
    assert "https://x/issues/1#issuecomment-1" in checks["feedback.ci"].evidence
    assert "https://x/runs/7" in checks["feedback.stuck"].evidence
    assert "https://x/runs/7" in checks["scale.metrics"].evidence


def test_execution_records_missing_fail_with_message(cfg):
    checks = _apply(cfg, _fake_gh())
    assert all(c.status == audit.FAIL for c in checks.values())
    assert "no execution record" in checks["feedback.ci"].evidence
    assert "no execution record" in checks["feedback.stuck"].evidence
    assert "no successful weekly step" in checks["scale.metrics"].evidence


def test_ci_retry_without_later_verify_fails(cfg):
    issue = {"number": 1, "url": "u", "comments": [ISSUE_RETRY_THEN_VERIFY["comments"][1], ISSUE_RETRY_THEN_VERIFY["comments"][0]]}
    assert _apply(cfg, _fake_gh([issue]))["feedback.ci"].status == audit.FAIL


def test_stuck_evidence_older_than_configured_hours_fails(cfg):
    run = {"databaseId": 7, "createdAt": _iso(14), "url": "https://x/runs/7", "event": "schedule"}
    assert _apply(cfg, _fake_gh(ops_runs=[run]))["feedback.stuck"].status == audit.FAIL
    cfg.data["stuck"]["evidence_max_hours"] = 24
    assert _apply(cfg, _fake_gh(ops_runs=[run]))["feedback.stuck"].status == audit.PASS


def test_weekly_step_older_than_eight_days_fails(cfg):
    run = {"databaseId": 7, "createdAt": _iso(24 * 9), "url": "u", "event": "schedule"}
    assert _apply(cfg, _fake_gh(ops_runs=[run], weekly_run_ids={7}))["scale.metrics"].status == audit.FAIL


def test_execution_records_gh_unavailable_does_not_crash(cfg):
    def broken(args):
        raise RuntimeError("no gh")

    checks = _apply(cfg, broken)
    assert all("no gh" in c.evidence and c.status == audit.FAIL for c in checks.values())


def test_gh_unavailable_with_full_config_stops_at_s3():
    def broken(args):
        raise RuntimeError("no gh")

    cfg = config.load(ROOT)
    cfg["alm"]["agent_login"] = "bot"
    assert audit.run(cfg).stage == "S5"
    assert audit.run(cfg, evidence=broken).stage == "S3"


def test_evidence_stops_repo_with_config_but_no_runs_at_s3():
    cfg = config.load(ROOT)
    cfg["alm"]["agent_login"] = "bot"
    assert audit.run(cfg).stage == "S5"
    assert audit.run(cfg, evidence=_fake_gh()).stage == "S3"
    r = audit.run(cfg, evidence=_fake_gh())
    assert _check(r, "feedback.ci").status == audit.FAIL
    assert _check(r, "scale.metrics").status == audit.FAIL


def test_output_notes_config_only_without_evidence(cfg):
    assert "未驗證執行紀錄" in audit.run(config.load(cfg.root, language="zh-TW")).to_markdown()
    assert "execution records were not verified" in audit.run(cfg).to_markdown()
    assert "execution records were not verified" not in audit.run(cfg, evidence=_fake_gh()).to_markdown()


def _identity_check():
    from agentintern.audit.model import PASS, Check
    from agentintern.premises import Premise
    return Check("perm.identity", Premise.PERMISSION, "S4", "perm.identity", PASS, "cfg")


def _apply_identity(cfg, login, runner):
    from agentintern.audit import evidence
    cfg["alm"]["agent_login"] = login
    check = _identity_check()
    evidence.apply_execution_records([check], cfg, runner)
    return check


BOT_PR = {"number": 155, "url": "https://x/pull/155", "author": {"login": "app/claude"}}
USER_PR = {"number": 1, "url": "https://x/pull/1", "author": {"login": "alice"}}


def test_perm_identity_passes_for_either_bot_spelling(cfg):
    for login in ("claude[bot]", "app/claude"):
        c = _apply_identity(cfg, login, _fake_gh(prs=[USER_PR, BOT_PR]))
        assert c.status == audit.PASS and "https://x/pull/155" in c.evidence


def test_perm_identity_user_needs_exact_match(cfg):
    assert _apply_identity(cfg, "alice", _fake_gh(prs=[USER_PR])).status == audit.PASS
    c = _apply_identity(cfg, "alic", _fake_gh(prs=[USER_PR]))
    assert c.status == audit.FAIL and "alic" in c.evidence


def test_perm_identity_fails_without_matching_pr(cfg):
    assert _apply_identity(cfg, "claude[bot]", _fake_gh(prs=[USER_PR])).status == audit.FAIL


def test_perm_identity_unset_explains(cfg):
    c = _apply_identity(cfg, "", _fake_gh(prs=[BOT_PR]))
    assert c.status == audit.FAIL and "alm.agent_login" in c.evidence


def test_perm_identity_gh_unavailable_does_not_crash(cfg):
    def broken(args):
        raise RuntimeError("no gh")

    c = _apply_identity(cfg, "claude[bot]", broken)
    assert c.status == audit.FAIL and "no gh" in c.evidence


def _verify_tests(cfg, *files, ignore=""):
    (cfg.root / ".gitignore").write_text(ignore)
    for rel in files:
        path = cfg.root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("")
    return _check(audit.run(cfg), "verify.tests")


@pytest.mark.parametrize("path", [
    "lib/foo.test.ts",
    "app/foo.spec.jsx",
    "pkg/foo_test.go",
    "pkg/test_foo.py",
    "pkg/foo_test.py",
    "components/__tests__/foo.js",
])
def test_colocated_test_file_counts_as_tests(cfg, path):
    check = _verify_tests(cfg, path)
    assert (check.status, check.evidence) == ("pass", path)


def test_committed_colocated_test_counts_as_tests(cfg):
    (cfg.root / "lib").mkdir()
    (cfg.root / "lib/foo.test.ts").write_text("")
    subprocess.run(["git", "-C", str(cfg.root), "add", "lib"], check=True)
    assert _check(audit.run(cfg), "verify.tests").status == "pass"


@pytest.mark.parametrize("path", [
    "node_modules/pkg/foo.test.js",
    "vendor/lib/foo_test.go",
    "web/dist/foo.spec.js",
    "build/test_foo.py",
    ".venv/lib/test_foo.py",
    "venv/test_foo.py",
])
def test_dependency_and_output_directories_do_not_count(cfg, path):
    assert _verify_tests(cfg, path).status == "fail"


def test_virtualenv_under_any_name_does_not_count(cfg):
    assert _verify_tests(cfg, "py311/pyvenv.cfg", "py311/lib/test_foo.py").status == "fail"


def test_git_ignored_test_file_does_not_count(cfg):
    assert _verify_tests(cfg, "out/foo.test.ts", ignore="out/\n").status == "fail"


@pytest.mark.parametrize("path", [
    "tsconfig.spec.json",
    "docker-compose.test.yml",
    ".env.test.local",
    "docs/api.spec.md",
    "src/latest.py",
    "src/contest.ts",
])
def test_config_and_lookalike_files_are_not_tests(cfg, path):
    assert _verify_tests(cfg, path).status == "fail"


def test_colocated_tests_do_not_satisfy_the_test_command_check(cfg):
    (cfg.root / "CLAUDE.md").write_text("# x\n## Architecture\n- a\n## Build\n`make`\n")
    (cfg.root / "foo.test.ts").write_text("")
    r = audit.run(cfg)
    assert _check(r, "knowledge.commands").status == "fail"
    assert r.stage == "S1"


def test_deleted_but_still_tracked_test_file_does_not_count(cfg):
    test_file = cfg.root / "foo.test.ts"
    test_file.write_text("")
    subprocess.run(["git", "-C", str(cfg.root), "add", "foo.test.ts"], check=True)
    test_file.unlink()
    assert _check(audit.run(cfg), "verify.tests").status == "fail"


WORKFLOW_CHECKS = ("verify.ci", "verify.deploy", "verify.report", "feedback.ci", "feedback.stuck", "scale.metrics")


def _write_workflow(cfg, text):
    (cfg.root / ".github/workflows").mkdir(parents=True, exist_ok=True)
    (cfg.root / ".github/workflows/w.yml").write_text(text)


def _workflow(cfg, text):
    _write_workflow(cfg, text)
    return audit.run(cfg)


@pytest.mark.parametrize("template", sorted((ROOT / "templates/workflows").glob("*.yml")), ids=lambda p: p.name)
def test_no_workflow_template_routes_ci_failures_back(cfg, template):
    assert _check(_workflow(cfg, template.read_text()), "feedback.ci").status == audit.FAIL


def test_words_in_workflow_comments_satisfy_no_check(cfg):
    r = _workflow(cfg, (
        "# on: workflow_run, pull_request; schedule: stuck; 'failure'\n"
        "# push:\n"
        "#   branches: [main]\n"
        "on: workflow_dispatch  # deploy: pytest, agentintern report, agentintern weekly\n"
        "jobs: {}\n"
    ))
    assert [c for c in WORKFLOW_CHECKS if _check(r, c).status == audit.PASS] == []


def test_deploy_named_only_in_a_comment_does_not_pass(cfg):
    r = _workflow(cfg, "on:\n  push:\n    branches: [main]\njobs:\n  t:\n    steps:\n      - run: make  # deploy later\n")
    assert _check(r, "verify.deploy").status == audit.FAIL


def test_gitlab_ci_comments_satisfy_no_check(cfg):
    (cfg.root / ".gitlab-ci.yml").write_text("# merge_request runs pytest\ntest:\n  script: make  # agentintern weekly\n")
    r = audit.run(cfg)
    assert _check(r, "verify.ci").status == audit.WARN
    assert _check(r, "scale.metrics").status == audit.FAIL


@pytest.mark.parametrize("quoted", ['"issue #1"', "'issue #1'"])
def test_hash_inside_a_quoted_string_is_not_a_comment(cfg, quoted):
    r = _workflow(cfg, f"on: pull_request\njobs:\n  t:\n    steps:\n      - run: echo {quoted} && pytest\n")
    assert _check(r, "verify.ci").status == audit.PASS


@pytest.mark.parametrize("line", [
    "name: Don't ship  # don't run pytest here",
    'name: 5" disk  # the "pytest" step',
])
def test_quote_mark_inside_a_word_does_not_hide_a_comment(cfg, line):
    r = _workflow(cfg, f"on: pull_request\n{line}\njobs: {{}}\n")
    assert _check(r, "verify.ci").status == audit.WARN


def test_failure_message_alone_does_not_route_ci_failures_back(cfg):
    r = _workflow(cfg, (
        "on:\n  workflow_run:\n    workflows: [ci]\n"
        "jobs:\n  t:\n    if: github.event.workflow_run.conclusion == 'success'\n"
        "    steps:\n      - run: make review || echo 'the review failed'\n"
    ))
    assert _check(r, "feedback.ci").status == audit.FAIL


@pytest.mark.parametrize("condition", [
    "github.event.workflow_run.conclusion == 'failure'",
    "github.event.workflow_run.conclusion != 'success'",
    "contains(fromJSON('[\"failure\",\"timed_out\"]'), github.event.workflow_run.conclusion)",
    "'failure' == github.event.workflow_run.conclusion",
    "github.event.workflow_run.conclusion == 'timed_out' || github.event.workflow_run.conclusion == 'failure'",
    '[ "${{ github.event.workflow_run.conclusion }}" != "success" ]',
    '[ "${{ github.event.workflow_run.conclusion }}" = "failure" ]',
    '[ "$CONCLUSION" = "failure" ]',
])
def test_workflow_that_acts_on_a_failed_run_routes_ci_failures_back(cfg, condition):
    r = _workflow(cfg, f"on:\n  workflow_run:\n    workflows: [ci]\njobs:\n  t:\n    if: >\n      {condition}\n")
    assert _check(r, "feedback.ci").status == audit.PASS


@pytest.mark.parametrize("condition, step", [
    ("github.event.workflow_run.conclusion == 'success'", "if: steps.review.outcome == 'failure'"),
    ("github.event.workflow_run.conclusion == 'success'", "run: gh api x -f state='failure'"),
    ("github.event.workflow_run.conclusion == 'success' && steps.review.outcome == 'failure'", "run: make"),
    ("steps.review.outcome == 'failure' || github.event.workflow_run.conclusion == 'success'", "run: make"),
])
def test_failure_of_something_else_does_not_route_ci_failures_back(cfg, condition, step):
    r = _workflow(cfg, (
        "on:\n  workflow_run:\n    workflows: [ci]\n"
        f"jobs:\n  t:\n    if: {condition}\n    steps:\n      - {step}\n"
    ))
    assert _check(r, "feedback.ci").status == audit.FAIL


TEST_COMMANDS = [
    "pnpm test",
    "pnpm run test",
    "pnpm test:unit",
    "pnpm -r test",
    "pnpm --recursive run test",
    "pnpm --filter web test",
    "pnpm --filter=web run test",
    "yarn test",
    "yarn run test",
    "node --test",
    "node --import tsx --test test/*.test.ts",
    "bun test",
    "bun run test",
    "deno test",
    "dotnet test",
    "python -m unittest discover",
    "./mvnw test",
    "./gradlew test",
]

NOT_TEST_COMMANDS = [
    "pnpm testing",
    "yarn testing",
    "bun testing",
    "pnpm build",
    "pnpm --filter test build",
    "node --testing",
    "node --test-reporter=spec report.js",
    "node build.js --test",
    "pnpm add -D unittest-xml",
]


def _ci_running(cfg, command):
    return _check(_workflow(cfg, f"on: pull_request\njobs:\n  t:\n    steps:\n      - run: {command}\n"), "verify.ci")


def _doc_naming(cfg, command):
    (cfg.root / "CLAUDE.md").write_text(f"# x\nBuild with `make`; check with `{command}`.\n")
    return _check(audit.run(cfg), "knowledge.commands")


@pytest.mark.parametrize("command", TEST_COMMANDS)
def test_ci_that_runs_a_test_command_on_pull_requests_passes(cfg, command):
    assert _ci_running(cfg, command).status == audit.PASS


@pytest.mark.parametrize("command", NOT_TEST_COMMANDS)
def test_ci_command_that_only_looks_like_a_test_does_not_pass(cfg, command):
    assert _ci_running(cfg, command).status == audit.WARN


@pytest.mark.parametrize("command", TEST_COMMANDS)
def test_agent_doc_test_command_is_recognised(cfg, command):
    assert _doc_naming(cfg, command).status == audit.PASS


@pytest.mark.parametrize("command", NOT_TEST_COMMANDS)
def test_agent_doc_lookalike_is_not_a_test_command(cfg, command):
    assert _doc_naming(cfg, command).status == audit.FAIL


@pytest.mark.parametrize("flag", ["--a", "--import"])
def test_long_run_of_node_flags_does_not_stall_the_audit(cfg, flag):
    command = "node " + f"{flag} " * 80 + "x"
    _write_workflow(cfg, f"on: pull_request\njobs:\n  t:\n    steps:\n      - run: {command}\n")
    (cfg.root / "CLAUDE.md").write_text(f"# x\n`{command}`\n")
    audited = subprocess.run(
        [sys.executable, "-m", "agentintern.cli", "-C", str(cfg.root), "audit", "--json"],
        env={**os.environ, "PYTHONPATH": str(ROOT / "src")}, capture_output=True, text=True, timeout=30, check=True,
    )
    assert {c["id"]: c["status"] for c in json.loads(audited.stdout)["checks"]}["verify.ci"] == audit.WARN
