import re
from pathlib import Path

AGENT_YML = (Path(__file__).parents[1] / ".github/workflows/agent.yml").read_text(encoding="utf-8")


def _step(name: str) -> str:
    start = AGENT_YML.index(f"- name: {name}")
    end = AGENT_YML.find("\n      - ", start + 1)
    return AGENT_YML[start:end]


def _minutes(text: str) -> int:
    return int(re.search(r"timeout-minutes: (\d+)", text).group(1))


def test_block_step_runs_when_the_run_failed_or_was_cancelled():
    step = _step("Block the task when the run failed before a report")
    assert "failure()" in step and "cancelled()" in step


def test_agent_step_times_out_before_the_job_so_the_block_step_can_run():
    job_header = AGENT_YML[:AGENT_YML.index("steps:")]
    assert _minutes(_step("Claude Code")) < _minutes(job_header)
