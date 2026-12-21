import json
import os
import re
import subprocess
from pathlib import Path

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


def test_the_job_that_comments_does_not_check_out_the_pr():
    job = _job("comment")
    assert "agentintern report opinion" in job
    assert "ref:" not in job and "CLAUDE_CODE_OAUTH_TOKEN" not in job


def _run_with_fake_cli(tmp_path, result):
    work, out, args = tmp_path / "work", tmp_path / "opinion.json", tmp_path / "args"
    work.mkdir()
    (tmp_path / "result.json").write_text(json.dumps(result))
    cli = tmp_path / "cli"
    cli.write_text(f'#!/bin/sh\nprintf "%s\\n" "$@" > "{args}"\ncat "{tmp_path}/result.json"\n')
    cli.chmod(0o755)
    p = subprocess.run([KIT / "run.sh", work, out], env={**os.environ, "VERIFIER_CLI": str(cli)},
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


def test_run_fails_when_the_verifier_returns_no_opinion(tmp_path):
    p, _, _ = _run_with_fake_cli(tmp_path, {"type": "result", "subtype": "error_max_turns"})
    assert p.returncode != 0


def test_the_agent_can_run_commands_in_its_sandbox():
    job = _job("verify")
    assert job.index("bubblewrap socat") < job.index("- name: Run the verifier")
    assert "CLAUDE_CODE_SUBPROCESS_ENV_SCRUB=1" in (KIT / "run.sh").read_text(encoding="utf-8")
