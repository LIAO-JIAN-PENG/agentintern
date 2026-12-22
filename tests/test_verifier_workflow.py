import json
import os
import re
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).parents[1]
KIT = ROOT / ".github/verifier"
VERIFIER_YML = (ROOT / ".github/workflows/verifier.yml").read_text(encoding="utf-8")


def _job(name: str) -> str:
    start = VERIFIER_YML.index(f"\n  {name}:\n")
    following = re.compile(r"\n  [\w-]+:\n").search(VERIFIER_YML, start + 1)
    return VERIFIER_YML[start:following.start() if following else None]


def test_the_job_that_runs_pr_code_cannot_write_and_takes_its_rules_from_main():
    job = _job("verify")
    assert ": write" not in job
    assert job.count("persist-credentials: false") == job.count("actions/checkout")
    assert "with: { path: trusted, persist-credentials: false }" in job
    assert "run: trusted/.github/verifier/run.sh" in job


def test_the_agent_step_gets_no_github_token():
    step = _job("verify").split("- name: Run the verifier", 1)[1].split("\n      - ", 1)[0]
    assert "CLAUDE_CODE_OAUTH_TOKEN" in step and "GH_TOKEN" not in step
    assert "GH_TOKEN" not in _job("verify").split("steps:", 1)[0]


def test_only_green_agent_prs_of_this_repo_are_verified():
    condition = _job("verify").split("if: >", 1)[1].split("runs-on:", 1)[0]
    for required in ("conclusion == 'success'", "event == 'pull_request'", "startsWith(github.event.workflow_run.head_branch, 'agent/')",
                     "head_repository.full_name == github.repository"):
        assert required in condition


def test_only_the_first_ci_run_on_a_commit_with_passing_tests_starts_the_verifier():
    job = _job("verify")
    assert "workflows/ci.yml/runs?head_sha=$HEAD_SHA&event=pull_request" in job and '[ "$first" = "$CI_RUN" ]' in job
    assert "actions/runs/$CI_RUN/jobs" in job and 'select(.name == "test" and .conclusion == "success")' in job
    assert "actions: read" in job


def test_no_file_of_the_pr_is_on_disk_while_tools_are_installed():
    job = _job("verify")
    pr_checkout = job.index("path: work/repo")
    for install in ("pip install", "npm install -g", "bubblewrap socat"):
        assert job.index(install) < pr_checkout
    assert job.count("pip install") == 1 and "work/repo[" not in job


def test_the_job_that_comments_does_not_check_out_the_pr():
    job = _job("comment")
    assert "agentintern report opinion" in job
    assert "ref:" not in job and "CLAUDE_CODE_OAUTH_TOKEN" not in job


def _run_with_fake_cli(tmp_path, result, env=()):
    work, out, args = tmp_path / "work", tmp_path / "opinion.json", tmp_path / "args"
    work.mkdir()
    (tmp_path / "result.json").write_text(json.dumps(result))
    cli = tmp_path / "cli"
    cli.write_text(f'#!/bin/sh\nprintf "%s\\n" "$@" > "{args}"\ncat "{tmp_path}/result.json"\n')
    cli.chmod(0o755)
    p = subprocess.run([KIT / "run.sh", work, out], env={**os.environ, "VERIFIER_CLI": str(cli), **dict(env)},
                       capture_output=True, text=True, check=False)
    return p, out, args


def test_run_keeps_only_the_opinion_and_its_cost(tmp_path):
    opinion = {"verdict": "mergeable", "findings": [], "checks": ["pytest"]}
    p, out, args = _run_with_fake_cli(tmp_path, {"type": "result", "structured_output": opinion, "total_cost_usd": 0.2,
                                                 "duration_ms": 68400, "permission_denials": [{"tool_input": "SECRET"}]})
    assert p.returncode == 0, p.stderr
    assert json.loads(out.read_text()) == {**opinion, "cost_usd": 0.2, "duration_s": 68}
    prompt = args.read_text()
    assert "have not seen the implementation process" in prompt and "## Language" not in prompt


def test_the_verifier_reads_and_writes_only_inside_its_work_folder(tmp_path):
    _, _, args = _run_with_fake_cli(tmp_path, {"structured_output": {"verdict": "mergeable", "findings": []}, "duration_ms": 0})
    granted = args.read_text().split("--allowedTools\n", 1)[1].split("\n--", 1)[0].splitlines()
    inside = f"/{(tmp_path / 'work').resolve()}/**"
    assert granted == ["Bash", f"Read({inside})", f"Grep({inside})", f"Glob({inside})", f"Edit({inside})"]


def test_an_opinion_that_contains_the_model_token_is_not_kept(tmp_path):
    leaked = {"verdict": "mergeable", "findings": [{"severity": "minor", "problem": "token sk-ant-oat-123"}]}
    p, out, _ = _run_with_fake_cli(tmp_path, {"structured_output": leaked, "duration_ms": 0},
                                   env={"CLAUDE_CODE_OAUTH_TOKEN": "sk-ant-oat-123"})
    assert p.returncode != 0 and not out.exists()


def test_run_fails_when_the_verifier_returns_no_opinion(tmp_path):
    p, _, _ = _run_with_fake_cli(tmp_path, {"type": "result", "subtype": "error_max_turns"})
    assert p.returncode != 0


def test_the_agent_can_run_commands_in_its_sandbox():
    job = _job("verify")
    assert job.index("bubblewrap socat") < job.index("- name: Run the verifier")
    assert "CLAUDE_CODE_SUBPROCESS_ENV_SCRUB=1" in (KIT / "run.sh").read_text(encoding="utf-8")


FAKE_GH = """
import json, sys
path = sys.argv[2]
pages = {"issues?state=all": [{"number": 12, "title": "Count files", "body": "Must count renames", "state": "open",
                               "created_at": "2026-12-01", "user": {"login": "maintainer"}},
                              {"number": 13, "title": "the PR", "body": "done", "state": "open", "created_at": "2026-12-02",
                               "user": {"login": "agent"}, "pull_request": {}}],
         "issues/comments?": [{"issue_url": "https://api.github.com/repos/o/r/issues/12", "user": {"login": "maintainer"},
                               "created_at": "2026-12-03", "body": "also deletions"}]}
if path == "repos/o/r/pulls/13":
    print(json.dumps({"head": {"ref": BRANCH}, "body": "I counted renames"}))
elif path == "repos/o/r/issues/12":
    print(json.dumps({"number": 12, "title": "Count files", "body": "Must count renames"}))
else:
    listing = next(v for k, v in pages.items() if path.startswith("repos/o/r/" + k))
    print(json.dumps(listing if path.endswith("page=1") else []))
"""


def _prepare(tmp_path, branch):
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    gh = bin_dir / "gh"
    gh.write_text(f"#!{sys.executable}\nBRANCH = {branch!r}\n{FAKE_GH}")
    gh.chmod(0o755)
    out = tmp_path / "work"
    p = subprocess.run([KIT / "prepare.sh", "o/r", "13", out], env={**os.environ, "PATH": f"{bin_dir}:{os.environ['PATH']}"},
                       capture_output=True, text=True, check=False)
    return p, out


def test_prepare_collects_the_issue_the_report_and_the_history_with_comments(tmp_path):
    p, out = _prepare(tmp_path, "agent/12-count-files")
    assert p.returncode == 0, p.stderr
    assert (out / "issue.md").read_text() == "# Issue #12: Count files\n\nMust count renames\n"
    assert (out / "implementer-report.md").read_text() == "I counted renames\n"
    issue, pr = json.loads((out / "alm-snapshot.json").read_text())
    assert issue["comments"] == [{"author": "maintainer", "created_at": "2026-12-03", "body": "also deletions"}]
    assert (issue["is_pr"], pr["is_pr"], pr["comments"]) == (False, True, [])
    assert sorted(p.name for p in out.iterdir()) == ["alm-snapshot.json", "implementer-report.md", "issue.md", "scratch"]


@pytest.mark.parametrize("branch", ["feature/12-x", "agent/abc-x"])
def test_prepare_refuses_a_branch_that_names_no_issue(tmp_path, branch):
    p, out = _prepare(tmp_path, branch)
    assert p.returncode != 0 and not (out / "issue.md").exists()


def test_the_prompt_asks_for_files_changed_outside_the_issue_scope():
    prompt = (KIT / "prompt.md").read_text(encoding="utf-8")
    assert "git -C repo diff --name-only main...pr" in prompt
    assert "not under the issue's `Scope` section" in prompt
    assert "unjustified file outside Scope is a reason for `needs_changes`" in prompt
    assert "no `Scope` section, say so in a finding" in prompt
