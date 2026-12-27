import json
import re
import shlex
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
TEMPLATES = sorted((ROOT / "templates/workflows").glob("*.yml"))
REPORT_GATE = ROOT / "templates/workflows/report-gate.yml"
FILL = re.compile(r"__FILL_[A-Z0-9]+(?:_[A-Z0-9]+)*__")


def _header_and_body(template: str) -> tuple[str, str]:
    lines = template.splitlines(keepends=True)
    end = next(i for i, line in enumerate(lines) if not line.startswith("#"))
    return "".join(lines[:end]), "".join(lines[end:])


def _run_scripts(workflow: str) -> list[str]:
    return re.findall(r"^ *(?:- )?run: (.*)$", workflow, re.MULTILINE)


def test_templates_are_found():
    assert REPORT_GATE in TEMPLATES


@pytest.mark.parametrize("template", TEMPLATES, ids=lambda p: p.name)
def test_every_value_to_fill_is_listed_at_the_top_of_the_template(template):
    header, body = _header_and_body(template.read_text(encoding="utf-8"))
    assert set(FILL.findall(header)) == set(FILL.findall(body))
    assert template.read_text(encoding="utf-8").count("__FILL") == len(FILL.findall(header + body))


def test_report_gate_reruns_when_the_description_is_edited():
    types = re.search(r"pull_request:\n\s+types: \[(.*)\]", REPORT_GATE.read_text(encoding="utf-8")).group(1)
    assert [t.strip() for t in types.split(",")] == ["opened", "synchronize", "reopened", "edited"]


def test_report_gate_only_checks_agent_branches():
    assert "    if: startsWith(github.head_ref, 'agent/')\n" in REPORT_GATE.read_text(encoding="utf-8")


def test_report_gate_installs_agentintern_from_a_fixed_commit_and_never_from_a_checkout():
    workflow = REPORT_GATE.read_text(encoding="utf-8")
    assert [s for s in _run_scripts(workflow) if "pip install" in s] == [
        'pip install "git+https://github.com/LIAO-JIAN-PENG/agentintern@__FILL_AGENTINTERN_SHA__"'
    ]
    assert re.findall(r"uses: (\S+)", workflow) == ["actions/setup-python@v5"]


def test_report_gate_only_has_read_permissions():
    workflow = REPORT_GATE.read_text(encoding="utf-8")
    assert workflow.count("permissions:") == 1
    granted = re.search(r"^permissions:\n((?:  .+\n)+)", workflow, re.MULTILINE).group(1)
    assert granted.split("\n")[:-1] == ["  pull-requests: read"]


def test_report_gate_keeps_expressions_out_of_shell_commands():
    assert not [s for s in _run_scripts(REPORT_GATE.read_text(encoding="utf-8")) if "${{" in s]


def _executable(path: Path, script: str) -> None:
    path.write_text("#!/bin/sh\n" + script + "\n", encoding="utf-8")
    path.chmod(0o755)


def _check_description(tmp_path: Path, body: str, branch: str = "agent/7-thing") -> subprocess.CompletedProcess:
    bin_dir, workspace = tmp_path / "bin", tmp_path / "workspace"
    bin_dir.mkdir()
    workspace.mkdir()
    (tmp_path / "body.md").write_text(body, encoding="utf-8")
    _executable(bin_dir / "gh", f'printf "%s\\n" "$@" > {shlex.quote(str(tmp_path / "gh-args"))}\n'
                                f"cat {shlex.quote(str(tmp_path / 'body.md'))}")
    main = "import sys; from agentintern.cli import main; sys.exit(main())"
    _executable(bin_dir / "agentintern",
                f'PYTHONPATH={shlex.quote(str(ROOT / "src"))} exec {shlex.quote(sys.executable)} -c {shlex.quote(main)} "$@"')
    script = next(s for s in _run_scripts(REPORT_GATE.read_text(encoding="utf-8")) if "gh pr view" in s)
    return subprocess.run(["/bin/bash", "-e", "-c", script], cwd=workspace, capture_output=True, text=True, check=False,
                          env={"PATH": f"{bin_dir}:/usr/bin:/bin", "PR": "3", "HEAD_REF": branch, "GITHUB_REPOSITORY": "o/r"})


def _description(evidence: str = "log", closes: str = "Closes #7") -> str:
    report = {"kind": "verify", "task": "7", "risk": "low", "change": {"files": 1},
              "criteria": [{"text": "works", "status": "pass", "evidence": [evidence]}]}
    return f"{closes}\n\n```json verify-report\n{json.dumps(report)}\n```\n"


def test_report_gate_passes_a_description_with_a_valid_report(tmp_path):
    done = _check_description(tmp_path, _description())
    assert done.returncode == 0, done.stderr


def test_report_gate_asks_for_the_description_of_this_pull_request_in_this_repository(tmp_path):
    done = _check_description(tmp_path, _description())
    assert done.returncode == 0, done.stderr
    asked = (tmp_path / "gh-args").read_text(encoding="utf-8").splitlines()
    assert asked == ["pr", "view", "3", "--repo", "o/r", "--json", "body", "-q", ".body"]


def test_report_gate_passes_a_report_citing_tests_it_has_not_checked_out(tmp_path):
    done = _check_description(tmp_path, _description(evidence="tests/test_thing.py::test_it_works"))
    assert done.returncode == 0, done.stderr


@pytest.mark.parametrize("body", [
    "Closes #7\n\nno report here\n",
    _description(closes="Part of #7"),
    "Closes #7\n\n```json verify-report\n{not json}\n```\n",
    'Closes #7\n\n```json verify-report\n{"kind": "verify", "task": "7"}\n```\n',
], ids=["no report", "does not close the issue", "broken json", "incomplete report"])
def test_report_gate_fails_a_description_without_a_valid_report(tmp_path, body):
    done = _check_description(tmp_path, body)
    assert done.returncode != 0
    assert "✖" in done.stderr


def test_report_gate_treats_the_description_as_data(tmp_path):
    done = _check_description(tmp_path, _description(evidence="$(touch owned) `touch owned`") + "\n$(touch owned)\n")
    assert done.returncode == 0, done.stderr
    assert not (tmp_path / "workspace" / "owned").exists()
