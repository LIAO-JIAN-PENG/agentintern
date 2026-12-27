import itertools
import json
import re
import shlex
import shutil
import subprocess
import sys
import textwrap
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


def _indent(line: str) -> int:
    return len(line) - len(line.lstrip(" "))


def _indented_past(lines: list[str], column: int) -> str:
    block = itertools.takewhile(lambda line: not line.strip() or _indent(line) > column, lines)
    return textwrap.dedent("\n".join(block)).strip("\n")


def _run_scripts(workflow: str) -> list[str]:
    lines, scripts = workflow.splitlines(), []
    for number, line in enumerate(lines):
        key = re.match(r"( *(?:- )?)run: (.*)$", line)
        if not key:
            continue
        column, value = len(key.group(1)), key.group(2)
        if value.startswith(("|", ">")):
            value = _indented_past(lines[number + 1:], column)
        scripts.append(value)
    return scripts


def test_multi_line_run_blocks_are_read_whole():
    workflow = ("    steps:\n      - run: one\n      - name: two\n        run: |\n          echo a\n\n"
                "          echo ${{ b }}\n      - run: |-\n          three\n        env: {}\n")
    assert _run_scripts(workflow) == ["one", "echo a\n\necho ${{ b }}", "three"]


@pytest.mark.parametrize("template", TEMPLATES, ids=lambda p: p.name)
def test_templates_keep_expressions_out_of_shell_commands(template):
    scripts = _run_scripts(template.read_text(encoding="utf-8"))
    assert scripts and not [s for s in scripts if "${{" in s]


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


AGENT = ROOT / "templates/workflows/agent.yml"
OUR_AGENT = ROOT / ".github/workflows/agent.yml"
AGENT_JOBS = ["run", "block-without-report", "record-usage"]
AGENTINTERN_SOURCE = "https://github.com/LIAO-JIAN-PENG/agentintern"
ROUTINE_ONLY = "if: steps.classify.outputs.routine == 'true'"


def _text(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def _block(text: str, key: str, indent: int = 0) -> str:
    found = re.search(rf"^ {{{indent}}}{re.escape(key)}:.*\n(?:(?: {{{indent + 1},}}.*)?\n)*", text, re.MULTILINE)
    return found.group(0).rstrip() if found else ""


def _job(path: Path, name: str) -> str:
    return _block(_block(_text(path), "jobs") + "\n", name, 2) + "\n"


def _steps(job: str) -> list[str]:
    steps = re.split(r"^(?=      - )", job.split("    steps:\n", 1)[1], flags=re.MULTILINE)
    return ["\n".join(line for line in step.splitlines() if not line.lstrip().startswith("#")).rstrip()
            for step in steps if step.strip()]


def _step(job: str, containing: str) -> str:
    [found] = [step for step in _steps(job) if containing in step]
    return found


def test_agent_template_has_the_same_three_jobs():
    for path in (AGENT, OUR_AGENT):
        assert re.findall(r"^  ([\w-]+):\n", _block(_text(path), "jobs"), re.MULTILINE) == AGENT_JOBS


@pytest.mark.parametrize("key", ["on", "concurrency", "permissions"])
def test_agent_template_keeps_who_may_start_the_agent_and_what_it_may_do(key):
    assert _block(_text(AGENT), key) == _block(_text(OUR_AGENT), key) != ""


@pytest.mark.parametrize("job", AGENT_JOBS)
def test_agent_template_keeps_the_conditions_each_job_runs_under(job):
    ours, template = _job(OUR_AGENT, job), _job(AGENT, job)
    for key in ("needs", "if", "runs-on", "permissions", "timeout-minutes", "outputs", "env"):
        assert _block(template, key, 4) == _block(ours, key, 4), key


@pytest.mark.parametrize("job,step", [
    ("run", "id: classify"),
    ("run", "id: usage"),
    ("run", "name: Upload usage totals"),
    ("run", "name: Upload audit log"),
    ("block-without-report", "agentintern task run-failed"),
    ("record-usage", "actions/download-artifact"),
    ("record-usage", "agentintern report usage"),
])
def test_agent_template_keeps_the_steps_that_guard_and_record_a_run(job, step):
    assert _step(_job(AGENT, job), step) == _step(_job(OUR_AGENT, job), step)


def test_agent_template_runs_no_agentintern_after_the_agent_step():
    steps = _steps(_job(AGENT, "run"))
    agent = next(i for i, step in enumerate(steps) if "claude-code-action" in step)
    assert not [step for step in steps[agent + 1:] if re.search(r"(?<![\w./-])agentintern\s", step)]


def test_agent_template_installs_agentintern_from_one_fixed_commit_in_every_job():
    workflow = _text(AGENT)
    assert _block(workflow, "env") == 'env:\n  AGENTINTERN_SHA: "__FILL_AGENTINTERN_SHA__"'
    for name in AGENT_JOBS:
        installs = [s for s in _run_scripts(_job(AGENT, name)) if "pip install" in s]
        assert installs == [f'pip install "git+{AGENTINTERN_SOURCE}@$AGENTINTERN_SHA"'], name


def test_agent_template_sets_up_the_project_only_for_a_routine_task_and_before_the_agent():
    steps = _steps(_job(AGENT, "run"))
    order = [next(i for i, step in enumerate(steps) if marker in step) for marker in
             ("pip install", "id: classify", "skills-plugin", "__FILL_SETUP_ACTION__", "docker run", "claude-code-action")]
    assert order == sorted(order)
    _, classify, *_, agent = order
    assert all(ROUTINE_ONLY in step for step in steps[classify + 1:agent + 1])


def test_agent_template_leaves_no_credential_in_the_checkout_the_install_can_read():
    assert "persist-credentials: false" in _step(_job(AGENT, "run"), "actions/checkout")


def test_agent_template_prompt_follows_the_target_repository_instead_of_this_one():
    prompt = _block(_step(_job(AGENT, "run"), "claude-code-action") + "\n", "prompt", 10)
    words = prompt.replace("env.AGENTINTERN_TASK", "").lower()
    assert not [word for word in ("agentintern", "pytest", "ruff") if word in words]
    assert all(name in prompt for name in ("CLAUDE.md", "verify-report", "blocked-report", "inputs.ci_run", "Do not open a new PR"))


def test_agent_template_lets_only_the_actions_bot_in_and_loads_the_report_skills():
    step = _step(_job(AGENT, "run"), "claude-code-action")
    assert 'allowed_bots: "github-actions"' in step
    claude_args = next(line for line in step.splitlines() if "claude_args:" in line)
    assert "--permission-mode auto" in claude_args
    assert "--plugin-dir ${{ runner.temp }}/skills-plugin" in claude_args


def _skills_source(tmp_path: Path) -> tuple[Path, str]:
    source = tmp_path / "source"
    shutil.copytree(ROOT / "plugin", source / "plugin")
    git = ["git", "-C", str(source), "-c", "user.name=t", "-c", "user.email=t@t"]
    for args in (["init", "-q"], ["add", "."], ["commit", "-qm", "plugin"]):
        subprocess.run([*git, *args], check=True, capture_output=True)
    sha = subprocess.run([*git, "rev-parse", "HEAD"], check=True, capture_output=True, text=True).stdout.strip()
    return source, sha


def _files(root: Path) -> dict[str, bytes]:
    return {str(p.relative_to(root)): p.read_bytes() for p in sorted(root.rglob("*")) if p.is_file()}


def test_agent_template_takes_only_the_two_report_skills_from_the_same_commit(tmp_path):
    source, sha = _skills_source(tmp_path)
    runner_temp = tmp_path / "runner-temp"
    runner_temp.mkdir()
    redirect = tmp_path / "gitconfig"
    redirect.write_text(f'[url "{source.as_uri()}"]\n\tinsteadOf = {AGENTINTERN_SOURCE}\n', encoding="utf-8")
    [script] = [s for s in _run_scripts(_job(AGENT, "run")) if "skills-plugin" in s]
    done = subprocess.run(["/bin/bash", "-e", "-c", script], cwd=tmp_path, capture_output=True, text=True, check=False,
                          env={"PATH": "/usr/bin:/bin", "HOME": str(tmp_path), "GIT_CONFIG_NOSYSTEM": "1",
                               "GIT_CONFIG_GLOBAL": str(redirect), "RUNNER_TEMP": str(runner_temp), "AGENTINTERN_SHA": sha})
    assert done.returncode == 0, done.stderr
    expected = {name: data for name, data in _files(ROOT / "plugin").items()
                if name.startswith((".claude-plugin/", "skills/verify-report/", "skills/blocked-report/"))}
    assert _files(runner_temp / "skills-plugin") == expected


def _install_dependencies(tmp_path: Path, container_does: str) -> tuple[subprocess.CompletedProcess, Path, list[str]]:
    repo, bin_dir = tmp_path.resolve() / "repo", tmp_path.resolve() / "bin"
    repo.mkdir()
    bin_dir.mkdir()
    (repo / ".gitignore").write_text("node_modules/\n", encoding="utf-8")
    (repo / "CLAUDE.md").write_text("rules\n", encoding="utf-8")
    git = ["git", "-C", str(repo), "-c", "user.name=t", "-c", "user.email=t@t"]
    for args in (["init", "-q"], ["add", "."], ["commit", "-qm", "start"]):
        subprocess.run([*git, *args], check=True, capture_output=True)
    recorded = tmp_path / "docker-args"
    _executable(bin_dir / "docker", f'printf "%s\\n" "$@" > {shlex.quote(str(recorded))}\n{container_does}')
    [script] = [s for s in _run_scripts(_job(AGENT, "run")) if "docker run" in s]
    done = subprocess.run(["/bin/bash", "-e", "-c", script], cwd=repo, capture_output=True, text=True, check=False,
                          env={"PATH": f"{bin_dir}:/usr/bin:/bin", "HOME": str(tmp_path), "GH_TOKEN": "token-value",
                               "INSTALL_IMAGE": "node:24", "INSTALL_COMMAND": "npm ci --ignore-scripts"})
    return done, repo, recorded.read_text(encoding="utf-8").splitlines()


def test_agent_template_installs_dependencies_in_a_container_without_secrets(tmp_path):
    done, repo, args = _install_dependencies(tmp_path, "mkdir node_modules && echo x > node_modules/dep")
    assert done.returncode == 0, done.stdout + done.stderr
    assert args[:2] == ["run", "--rm"]
    assert args[-4:] == ["node:24", "sh", "-c", "npm ci --ignore-scripts"]
    assert args[args.index("-w") + 1] == str(repo)
    assert [args[i + 1] for i, a in enumerate(args) if a == "-v"] == [
        f"{repo}:{repo}", f"{repo}/.git:{repo}/.git:ro",
        f"{repo}/.claude:{repo}/.claude:ro", f"{repo}/.agentintern:{repo}/.agentintern:ro"]
    assert [args[i + 1] for i, a in enumerate(args) if a == "-e"] == ["HOME=/tmp"]
    assert "--user" in args
    assert not [a for a in args if "token-value" in a or "GH_TOKEN" in a or a in ("--privileged", "--env-file", "--env")]


def test_agent_template_stops_when_the_install_fails(tmp_path):
    done, _, _ = _install_dependencies(tmp_path, "exit 3")
    assert done.returncode == 3


@pytest.mark.parametrize("container_does", ["echo changed >> CLAUDE.md", "echo new > added.txt"],
                         ids=["changes a tracked file", "adds a file"])
def test_agent_template_stops_when_the_install_changed_the_project(tmp_path, container_does):
    done, _, _ = _install_dependencies(tmp_path, container_does)
    assert done.returncode != 0
    assert container_does.split()[-1] in done.stdout
