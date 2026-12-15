import re
from pathlib import Path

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
    assert "del(.result)" in totals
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
