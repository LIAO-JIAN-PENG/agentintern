import re
from pathlib import Path

CI_YML = (Path(__file__).parents[1] / ".github/workflows/ci.yml").read_text(encoding="utf-8")


def _job(name: str) -> str:
    start = CI_YML.index(f"\n  {name}:\n")
    following = re.compile(r"\n  [\w-]+:\n").search(CI_YML, start + 1)
    return CI_YML[start:following.start() if following else None]


def test_editing_the_pr_description_reruns_the_report_gate():
    types = re.search(r"pull_request:\n\s+types: \[(.*)\]", CI_YML).group(1)
    assert [t.strip() for t in types.split(",")] == ["opened", "synchronize", "reopened", "edited"]
    assert "edited" not in _job("report-gate")


def test_a_description_edit_skips_tests_without_replacing_the_earlier_test_result():
    job = _job("test")
    assert "if: github.event.action != 'edited'" in job
    assert "name: ${{ github.event.action == 'edited' && 'test-not-rerun' || 'test' }}" in job
