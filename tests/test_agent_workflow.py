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


def test_block_job_runs_on_a_fresh_runner_when_the_agent_job_failed_or_was_cancelled():
    job = _job("block-on-failure")
    assert "needs: run" in job and "always()" in job
    assert "needs.run.result == 'failure'" in job and "needs.run.result == 'cancelled'" in job


def test_block_job_installs_agentintern_from_its_own_checkout_not_editable():
    job = _job("block-on-failure")
    assert "actions/checkout" in job and "pip install ." in job and "-e" not in job
