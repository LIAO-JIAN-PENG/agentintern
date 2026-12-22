import json
import re
import shutil
import subprocess
import textwrap
from pathlib import Path

import pytest

from agentintern import evals

CLI_CALL = re.compile(r"(?<![\w./-])agentintern\s")
AGENT_YML = (Path(__file__).parents[1] / ".github/workflows/agent.yml").read_text(encoding="utf-8")


def _job(name: str) -> str:
    start = AGENT_YML.index(f"\n  {name}:\n")
    following = re.compile(r"\n  [\w-]+:\n").search(AGENT_YML, start + 1)
    return AGENT_YML[start:following.start() if following else None]


def test_agent_job_runs_no_agentintern_after_the_agent_step():
    agent_step_onward = _job("run").split("- name: Claude Code", 1)[1]
    later_steps = agent_step_onward.split("\n      - ", 1)[1]
    assert not CLI_CALL.search(later_steps)


def test_block_job_runs_on_a_fresh_runner_after_every_routine_run_however_it_ended():
    job = _job("block-without-report")
    condition = job.split("if:", 1)[1].split("runs-on:", 1)[0]
    assert "needs: run" in job and "always()" in condition
    assert "needs.run.outputs.routine == 'true'" in condition
    assert "needs.run.result" not in condition
    assert "agentintern task run-failed" in job


def test_block_job_installs_agentintern_from_its_own_checkout_not_editable():
    job = _job("block-without-report")
    assert "actions/checkout" in job and "pip install ." in job and "-e" not in job


OPS_YML = (Path(__file__).parents[1] / ".github/workflows/ops.yml").read_text(encoding="utf-8")


def test_agent_workflow_accepts_auto_dispatch_with_one_task_number_everywhere():
    assert "workflow_dispatch:" in AGENT_YML and "issue:" in AGENT_YML
    assert "github.event_name == 'workflow_dispatch'" in _job("run")
    bare = re.findall(r"\$\{\{ github\.event\.issue\.number \}\}", AGENT_YML)
    assert not bare, "every task reference must also accept inputs.issue"


def test_non_routine_auto_dispatched_task_leaves_the_in_progress_state():
    classify_step = _job("run").split("id: classify", 1)[1].split("\n      - ", 1)[0]
    failed = next(line for line in classify_step.splitlines() if "-ne 0" in line)
    assert "--remove-label agent-ready" in failed and "--remove-label agent:in-progress" in failed


def test_ops_runs_auto_dispatch_serially_and_may_start_workflows():
    assert "agentintern auto-dispatch" in OPS_YML
    assert "actions: write" in OPS_YML
    assert "group: ops" in OPS_YML and "cancel-in-progress: false" in OPS_YML
    assert re.search(r"issues:\n\s+types: \[closed\]", OPS_YML)


def test_claude_code_step_allows_only_the_actions_bot_that_auto_dispatch_runs_as():
    agent_step = _job("run").split("- name: Claude Code", 1)[1].split("\n      - ", 1)[0]
    assert 'allowed_bots: "github-actions"' in agent_step
    assert "*" not in agent_step.split("allowed_bots:", 1)[1].splitlines()[0]


def test_allowed_bots_comes_with_an_explicit_permission_mode():
    agent_step = _job("run").split("- name: Claude Code", 1)[1].split("\n      - ", 1)[0]
    claude_args = next(line for line in agent_step.splitlines() if "claude_args:" in line)
    assert "allowed_bots:" not in agent_step or "--permission-mode auto" in claude_args


FEEDBACK_YML = (Path(__file__).parents[1] / ".github/workflows/feedback.yml").read_text(encoding="utf-8")


def test_feedback_restarts_the_agent_instead_of_commenting():
    assert "agentintern task ci-retry" in FEEDBACK_YML and "actions: write" in FEEDBACK_YML
    assert "gh issue comment" not in FEEDBACK_YML


def test_agent_workflow_takes_ci_run_and_tells_the_agent_to_reuse_the_branch():
    assert re.search(r"ci_run:\n(?:\s+.*\n)*?\s+required: false", AGENT_YML)
    assert "inputs.ci_run" in AGENT_YML and "Do not open a new PR" in AGENT_YML


def test_usage_is_recorded_after_every_run_that_left_an_execution_file():
    run = _job("run")
    claude_step = run.split("- name: Claude Code", 1)[1].split("\n      - ", 1)[0]
    assert "id: agent" in claude_step
    totals = run.split("id: usage", 1)[1].split("\n      - ", 1)[0]
    assert "always()" in totals and "steps.agent.outputs.execution_file != ''" in totals
    assert "del(" not in totals
    record = _job("record-usage")
    condition = record.split("if:", 1)[1].split("runs-on:", 1)[0]
    assert "needs: run" in record and "always()" in condition
    assert "needs.run.outputs.usage == 'true'" in condition
    assert "agentintern report usage" in record and "--from usage/usage.json" in record


def test_record_usage_job_installs_from_its_own_checkout_not_editable():
    job = _job("record-usage")
    assert "actions/checkout" in job and "pip install ." in job and "-e" not in job
    assert "actions/download-artifact" in job


def test_a_run_without_an_execution_file_skips_recording_without_failing():
    run = _job("run")
    totals = run.split("id: usage", 1)[1].split("\n      - ", 1)[0]
    assert "|| true" in totals
    assert "usage: ${{ steps.usage.outputs.recorded }}" in run


def _usage_step_script() -> str:
    step = _job("run").split("id: usage", 1)[1].split("\n      - ", 1)[0]
    return textwrap.dedent(step.split("run: |\n", 1)[1])


def _run_usage_step(tmp_path: Path, execution: str | None) -> tuple[subprocess.CompletedProcess, Path, Path]:
    temp = tmp_path / "runner-temp"
    temp.mkdir()
    github_output = tmp_path / "github-output"
    github_output.touch()
    execution_file = tmp_path / "execution.json"
    if execution is not None:
        execution_file.write_text(execution, encoding="utf-8")
    env = {"PATH": "/usr/bin:/bin:/usr/local/bin:/opt/homebrew/bin", "EXECUTION_FILE": str(execution_file),
           "RUNNER_TEMP": str(temp), "GITHUB_OUTPUT": str(github_output)}
    done = subprocess.run(["bash", "-e", "-c", _usage_step_script()], env=env, check=False, capture_output=True, text=True)
    return done, temp / "usage.json", github_output


needs_jq = pytest.mark.skipif(shutil.which("jq") is None, reason="jq is not installed")

TRANSCRIPT = [
    {"type": "system", "subtype": "init", "cwd": "/home/runner/work/private", "tools": ["Bash"], "mcp_servers": []},
    {"type": "assistant", "message": {"content": [{"type": "text", "text": "SECRET-TRANSCRIPT"}]}},
    {"type": "result", "subtype": "success", "result": "SECRET-RESULT", "session_id": "SECRET-SESSION",
     "is_error": False, "num_turns": 7, "duration_ms": 90500, "duration_api_ms": 80000,
     "total_cost_usd": 1.25, "new_upstream_field": {"token": "SECRET-NEW-FIELD"},
     "usage": {"input_tokens": 100, "cache_creation_input_tokens": 20, "cache_read_input_tokens": 300,
               "output_tokens": 40, "service_tier": "standard", "server_tool_use": {"web_search_requests": 0}},
     "modelUsage": {"claude-sonnet-5-5": {"inputTokens": 100, "outputTokens": 40, "costUSD": 1.0, "contextWindow": 200000},
                    "claude-haiku-5-5": {"inputTokens": 5, "outputTokens": 1, "costUSD": 0.25, "webSearchRequests": 0}},
     "permission_denials": [{"tool_name": "Bash", "tool_input": {"command": "SECRET-COMMAND"}}]},
]


@needs_jq
def test_usage_step_outputs_only_the_fields_the_report_reads(tmp_path):
    done, usage, output = _run_usage_step(tmp_path, json.dumps(TRANSCRIPT))
    assert done.returncode == 0, done.stderr
    kept = json.loads(usage.read_text(encoding="utf-8"))
    assert set(kept) == {"model", "duration_ms", "total_cost_usd", "usage", "modelUsage"}
    assert set(kept["usage"]) == {"input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens", "output_tokens"}
    assert all(set(entry) == {"costUSD"} for entry in kept["modelUsage"].values())
    assert "SECRET" not in usage.read_text(encoding="utf-8")
    assert "recorded=true" in output.read_text(encoding="utf-8")


@needs_jq
def test_usage_step_drops_a_field_the_upstream_adds_later(tmp_path):
    result = dict(TRANSCRIPT[-1], brand_new="SECRET-LATER", usage={**TRANSCRIPT[-1]["usage"], "brand_new_usage": "SECRET-LATER"})
    done, usage, _ = _run_usage_step(tmp_path, json.dumps(result))
    assert done.returncode == 0, done.stderr
    assert "SECRET" not in usage.read_text(encoding="utf-8")


@needs_jq
def test_usage_step_output_is_read_by_report_usage(tmp_path):
    _, usage, _ = _run_usage_step(tmp_path, json.dumps(TRANSCRIPT))
    parsed = evals.parse_usage(usage.read_text(encoding="utf-8"))
    assert parsed == {"model": "claude-sonnet-5-5", "input_tokens": 420, "output_tokens": 40,
                      "cost_usd": 1.25, "duration_s": 90.5}
    assert parsed == evals.parse_usage(json.dumps(TRANSCRIPT))


@needs_jq
@pytest.mark.parametrize("execution", [None, "", "not json", "[]", '[{"type": "assistant"}]', "null", '"text"'])
def test_usage_step_skips_without_failing_when_there_is_nothing_to_record(tmp_path, execution):
    done, usage, output = _run_usage_step(tmp_path, execution)
    assert done.returncode == 0, done.stderr
    assert not usage.read_text(encoding="utf-8").strip()
    assert "recorded" not in output.read_text(encoding="utf-8")


@needs_jq
def test_usage_step_skips_when_the_result_has_the_wrong_shape(tmp_path):
    done, usage, output = _run_usage_step(tmp_path, json.dumps({"type": "result", "usage": "SECRET-STRING"}))
    assert done.returncode == 0, done.stderr
    assert not usage.read_text(encoding="utf-8").strip()
    assert "recorded" not in output.read_text(encoding="utf-8")


def _condition(job: str) -> str:
    return " ".join(job.split("if:", 1)[1].split("runs-on:", 1)[0].split()).removeprefix("> ")


def test_the_comment_trigger_requires_a_trusted_author():
    comment_branch = _condition(_job("run")).split("(github.event_name == 'issue_comment' && ", 1)[1]
    assert "||" not in comment_branch
    trusted = """contains(fromJSON('["OWNER","MEMBER","COLLABORATOR"]'), github.event.comment.author_association)"""
    assert trusted in comment_branch.removesuffix(")").split(" && ")


def test_feedback_only_follows_branches_of_this_repo():
    condition = _condition(FEEDBACK_YML)
    assert "||" not in condition
    assert "github.event.workflow_run.head_repository.full_name == github.repository" in condition.split(" && ")
