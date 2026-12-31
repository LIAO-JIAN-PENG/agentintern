import itertools
import json
import os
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


VERIFIER = ROOT / "templates/workflows/verifier.yml"
OUR_VERIFIER = ROOT / ".github/workflows/verifier.yml"
VERIFIER_JOBS = ["verify", "comment"]
TOOLS = ("/opt/homebrew/bin", "/usr/local/bin", "/usr/bin", "/bin")
needs_jq = pytest.mark.skipif(shutil.which("jq") is None, reason="jq is not installed")


def test_verifier_template_wakes_on_the_projects_ci_and_on_the_report_gate_template():
    name = re.search(r"^name: (.+)$", _text(REPORT_GATE), re.MULTILINE).group(1)
    assert _block(_text(VERIFIER), "on") == (
        f'on:\n  workflow_run:\n    workflows: ["__FILL_CI_WORKFLOW__", "{name}"]\n    types: [completed]')


def test_verifier_template_has_the_same_two_jobs_and_no_permission_by_default():
    for path in (VERIFIER, OUR_VERIFIER):
        assert re.findall(r"^  ([\w-]+):\n", _block(_text(path), "jobs"), re.MULTILINE) == VERIFIER_JOBS
    assert _block(_text(VERIFIER), "permissions") == _block(_text(OUR_VERIFIER), "permissions") == "permissions: {}"


@pytest.mark.parametrize("job", VERIFIER_JOBS)
def test_verifier_template_keeps_the_conditions_each_job_runs_under(job):
    ours, template = _job(OUR_VERIFIER, job), _job(VERIFIER, job)
    for key in ("needs", "if", "runs-on", "permissions", "timeout-minutes", "outputs"):
        assert _block(template, key, 4) == _block(ours, key, 4), key


def test_verifier_template_queues_the_reviews_of_one_commit_apart_from_events_that_never_review():
    assert _block(_text(VERIFIER), "concurrency") == (
        "concurrency:\n  group: verifier-${{ github.event.workflow_run.head_sha }}-${{ github.event.workflow_run.event }}-"
        "${{ github.event.workflow_run.conclusion }}\n  cancel-in-progress: false")


def test_verifier_template_takes_its_kit_and_its_cli_from_one_fixed_commit():
    assert _block(_text(VERIFIER), "env") == 'env:\n  AGENTINTERN_SHA: "__FILL_AGENTINTERN_SHA__"'
    kit = _step(_job(VERIFIER, "verify"), "path: trusted")
    for line in ("repository: LIAO-JIAN-PENG/agentintern", "ref: ${{ env.AGENTINTERN_SHA }}", "persist-credentials: false"):
        assert line in kit
    assert [s for s in _run_scripts(_text(VERIFIER)) if "pip install" in s] == [
        f'pip install "git+{AGENTINTERN_SOURCE}@$AGENTINTERN_SHA"']


def test_verifier_template_comments_from_the_default_branch_and_never_checks_out_the_pr():
    job = _job(VERIFIER, "comment")
    checkout = _step(job, "actions/checkout")
    assert "ref:" not in job and "repository:" not in checkout and "persist-credentials: false" in checkout
    assert "CLAUDE_CODE_OAUTH_TOKEN" not in job
    assert _step(job, "agentintern report opinion") == _step(_job(OUR_VERIFIER, "comment"), "agentintern report opinion")
    assert _block(job, "env", 4) == _block(_job(OUR_VERIFIER, "comment"), "env", 4)


def test_verifier_template_gives_the_model_token_to_the_verifier_step_only():
    steps = _steps(_job(VERIFIER, "verify"))
    [run] = [step for step in steps if "secrets." in step]
    assert run == _step(_job(OUR_VERIFIER, "verify"), "run.sh")
    assert _text(VERIFIER).count("secrets.") == 1


def test_verifier_template_does_nothing_more_unless_a_pr_is_to_be_reviewed():
    pick, *rest = _steps(_job(VERIFIER, "verify"))
    assert "id: pr" in pick
    assert rest and all("if: steps.pr.outputs.number" in step for step in rest)


def test_verifier_template_installs_after_checking_out_the_pr_and_right_before_the_token():
    job = _job(VERIFIER, "verify")
    steps = _steps(job)
    order = [next(i for i, step in enumerate(steps) if marker in step) for marker in
             ("__FILL_SETUP_ACTION__", "npm install -g", "path: work/repo", "prepare.sh", "docker run", "run.sh")]
    assert order == sorted(order)
    assert order[-1] == order[-2] + 1
    assert "bubblewrap socat" in steps[order[1]] and "@anthropic-ai/claude-code@2.1.353" in steps[order[1]]
    assert job.count("persist-credentials: false") == job.count("actions/checkout")


FAKE_GH_FOR_REVIEWS = """
import json, os, re, subprocess, sys
args = sys.argv[1:]
path = next(a for a in args if a.startswith("repos/"))
state = json.load(open(os.environ["FAKE_HUB"]))
route, _, query = path.removeprefix("repos/o/r/").partition("?")
asked = dict(p.split("=", 1) for p in query.split("&") if p)
if route == "actions/workflows":
    data = {"workflows": [{"id": i, "name": n} for n, i in state["workflows"].items()]}
elif m := re.fullmatch(r"actions/workflows/(\\d+)/runs", route):
    assert asked["head_sha"] == "abc" and asked["event"] == "pull_request", path
    data = {"workflow_runs": [r for r in state["runs"] if r["workflow_id"] == int(m[1])]}
elif m := re.fullmatch(r"actions/runs/(\\d+)/jobs", route):
    data = {"jobs": next(r["jobs"] for r in state["runs"] if r["id"] == int(m[1]))}
elif m := re.fullmatch(r"actions/runs/(\\d+)", route):
    data = state["verifier_runs"][m[1]]
elif route == "actions/artifacts":
    data = {"artifacts": [{"workflow_run": {"id": a["run"]}} for a in state["artifacts"] if a["name"] == asked["name"]]}
else:
    assert route == "pulls", path
    data = [{"number": 7, "head": {"sha": state["head"]}}]
print(subprocess.run(["jq", "-r", args[args.index("--jq") + 1]], input=json.dumps(data), capture_output=True,
                     text=True, check=True).stdout, end="")
"""


class _Hub:
    def __init__(self, tmp_path: Path):
        self.tmp_path = tmp_path
        self.state = {"workflows": {"Tests": 1, "report-gate": 2, "verifier": 3}, "head": "abc", "runs": [],
                      "artifacts": [], "verifier_runs": {"900": {"workflow_id": 3, "event": "workflow_run"}}}
        (tmp_path / "bin").mkdir()
        gh = tmp_path / "bin/gh"
        gh.write_text(f"#!{sys.executable}\n{FAKE_GH_FOR_REVIEWS}", encoding="utf-8")
        gh.chmod(0o755)

    def finish(self, workflow: str, run: int, conclusion: str | None, test_job: str | None = "success") -> None:
        jobs = [{"name": "unit", "conclusion": test_job}] if test_job else []
        self.state["runs"] = [r for r in self.state["runs"] if r["id"] != run]
        self.state["runs"].append({"id": run, "workflow_id": self.state["workflows"][workflow],
                                   "conclusion": conclusion, "jobs": jobs})

    def publish(self, name: str, run: int, workflow_id: int, event: str = "workflow_run") -> None:
        self.state["artifacts"].append({"name": name, "run": run})
        self.state["verifier_runs"][str(run)] = {"workflow_id": workflow_id, "event": event}

    def wake(self) -> subprocess.CompletedProcess:
        (self.tmp_path / "hub.json").write_text(json.dumps(self.state), encoding="utf-8")
        output = self.tmp_path / "output"
        output.write_text("", encoding="utf-8")
        [script] = [s for s in _run_scripts(_job(VERIFIER, "verify")) if "GITHUB_OUTPUT" in s]
        return subprocess.run(
            ["/bin/bash", "-e", "-c", script], cwd=self.tmp_path, capture_output=True, text=True, check=False,
            env={"PATH": ":".join((str(self.tmp_path / "bin"), *TOOLS)), "FAKE_HUB": str(self.tmp_path / "hub.json"),
                 "GITHUB_REPOSITORY": "o/r", "GITHUB_REPOSITORY_OWNER": "o", "GITHUB_OUTPUT": str(output),
                 "GITHUB_RUN_ID": "900", "HEAD_SHA": "abc", "HEAD_REF": "agent/1-x", "CI_WORKFLOW": "Tests",
                 "TEST_JOB": "unit"})

    def reviews(self) -> bool:
        done = self.wake()
        assert done.returncode == 0, done.stderr
        picked = (self.tmp_path / "output").read_text(encoding="utf-8").strip()
        assert picked in ("", "number=7")
        if picked:
            upload = _step(_job(VERIFIER, "verify"), "actions/upload-artifact")
            name = re.search(r"name: (\S+-)\$\{\{ env\.HEAD_SHA \}\}", upload).group(1) + "abc"
            self.publish(name, 901 + len(self.state["artifacts"]), 3)
        return bool(picked)


CI_OK, CI_FAILED = ("Tests", 10, "success"), ("Tests", 10, "failure")
GATE_OK, GATE_FAILED = ("report-gate", 20, "success"), ("report-gate", 20, "failure")


@needs_jq
@pytest.mark.parametrize("finished,reviewed", [
    ([CI_OK, GATE_OK], [False, True]),
    ([GATE_OK, CI_OK], [False, True]),
    ([GATE_FAILED, CI_OK, ("report-gate", 21, "success")], [False, True]),
    ([CI_OK, GATE_OK, CI_OK], [False, True, False]),
    ([CI_OK, GATE_OK, ("Tests", 11, "success"), ("report-gate", 21, "success")], [False, True, False, False]),
    ([GATE_OK, ("report-gate", 21, "failure"), CI_OK], [False, False]),
    ([CI_OK, ("Tests", 11, "failure"), GATE_OK], [False, False]),
    ([CI_FAILED, GATE_OK, CI_OK], [False, True]),
    ([CI_OK, ("Tests", 11, None), GATE_OK, ("Tests", 11, "success")], [False, False, True]),
], ids=["CI first", "report first", "report added later", "CI rerun after the review",
        "description edited after the review", "latest report fails", "latest CI fails", "CI passes on a rerun",
        "latest CI still running"])
def test_verifier_template_reviews_a_commit_once_when_both_checks_pass(tmp_path, finished, reviewed):
    hub, seen = _Hub(tmp_path), []
    for workflow, run, conclusion in finished:
        hub.finish(workflow, run, conclusion)
        if conclusion == "success":
            seen.append(hub.reviews())
    assert seen == reviewed


@needs_jq
def test_verifier_template_reviews_once_when_both_checks_finish_before_either_event_is_handled(tmp_path):
    hub = _Hub(tmp_path)
    hub.finish(*CI_OK)
    hub.finish(*GATE_OK)
    assert [hub.reviews(), hub.reviews()] == [True, False]


@needs_jq
@pytest.mark.parametrize("test_job", ["failure", "skipped", None], ids=["fails", "is skipped", "is missing"])
def test_verifier_template_does_not_review_a_commit_whose_test_job(tmp_path, test_job):
    hub = _Hub(tmp_path)
    hub.finish(*CI_OK, test_job=test_job)
    hub.finish(*GATE_OK)
    assert not hub.reviews()


@needs_jq
def test_verifier_template_is_not_silenced_by_an_artifact_another_workflow_uploaded(tmp_path):
    hub = _Hub(tmp_path)
    hub.finish(*CI_OK)
    hub.finish(*GATE_OK)
    hub.publish("opinion-abc", 500, 1)
    assert hub.reviews()


@needs_jq
def test_verifier_template_is_not_silenced_by_its_own_workflow_file_as_a_pr_rewrote_it(tmp_path):
    hub = _Hub(tmp_path)
    hub.finish(*CI_OK)
    hub.finish(*GATE_OK)
    hub.publish("opinion-abc", 500, 3, event="pull_request")
    assert hub.reviews()


@needs_jq
def test_verifier_template_says_so_when_a_workflow_it_waits_for_does_not_exist(tmp_path):
    hub = _Hub(tmp_path)
    hub.finish(*CI_OK)
    del hub.state["workflows"]["report-gate"]
    done = hub.wake()
    assert done.returncode != 0 and "no workflow is named report-gate" in done.stderr


def _git(repo: Path, *args: str) -> str:
    done = subprocess.run(["git", "-C", str(repo), "-c", "user.name=t", "-c", "user.email=t@t", *args],
                          check=True, capture_output=True, text=True)
    return done.stdout.strip()


def _commit(repo: Path, name: str, text: str = "x\n") -> str:
    (repo / name).parent.mkdir(parents=True, exist_ok=True)
    (repo / name).write_text(text, encoding="utf-8")
    _git(repo, "add", name)
    _git(repo, "commit", "-qm", name)
    return _git(repo, "rev-parse", "HEAD")


DESCRIPTION = ".agentintern/verifier-environment.md"


def _collect(tmp_path: Path, on_default_branch: bool, in_the_pr: bool = False):
    repo, prepare = tmp_path / "work/repo", tmp_path / "trusted/.github/verifier/prepare.sh"
    repo.mkdir(parents=True)
    prepare.parent.mkdir(parents=True)
    _executable(prepare, f'echo "$@" > {shlex.quote(str(tmp_path / "prepared"))}')
    _git(repo, "init", "-q", "-b", "master")
    fork = _commit(repo, "a.py")
    if on_default_branch:
        fork = _commit(repo, DESCRIPTION)
    _git(repo, "checkout", "-qb", "work")
    head = _commit(repo, "b.py")
    if in_the_pr:
        head = _commit(repo, DESCRIPTION)
    _git(repo, "checkout", "-q", "master")
    _git(repo, "update-ref", "refs/remotes/origin/master", _commit(repo, "later.py"))
    _git(repo, "tag", "origin/master", head)
    _git(repo, "remote", "add", "origin", "https://example.invalid/o/r")
    _git(repo, "checkout", "-q", "--detach", head)
    _git(repo, "branch", "-qD", "master", "work")
    [script] = [s for s in _run_scripts(_job(VERIFIER, "verify")) if "prepare.sh" in s]
    done = subprocess.run(["/bin/bash", "-e", "-c", script], cwd=tmp_path, capture_output=True, text=True, check=False,
                          env={"PATH": ":".join(TOOLS), "HOME": str(tmp_path), "DEFAULT_BRANCH": "master",
                               "GITHUB_REPOSITORY": "o/r", "PR": "7"})
    return done, repo, fork, head


def test_verifier_template_compares_the_pr_with_where_it_left_a_default_branch_not_named_main(tmp_path):
    done, repo, fork, head = _collect(tmp_path, on_default_branch=True)
    assert done.returncode == 0, done.stdout + done.stderr
    assert _git(repo, "rev-parse", "refs/heads/main", "refs/heads/pr").split() == [fork, head]
    assert _git(repo, "symbolic-ref", "HEAD") == "refs/heads/pr"
    assert _git(repo, "remote") == ""
    assert (tmp_path / "prepared").read_text(encoding="utf-8") == "o/r 7 work\n"


@pytest.mark.parametrize("in_the_pr", [False, True], ids=["nowhere", "only in the PR"])
def test_verifier_template_stops_without_an_environment_description_from_the_default_branch(tmp_path, in_the_pr):
    done, _, _, _ = _collect(tmp_path, on_default_branch=False, in_the_pr=in_the_pr)
    assert done.returncode != 0
    assert DESCRIPTION in done.stdout
    assert not (tmp_path / "prepared").exists()


def _install_for_review(tmp_path: Path, container_does: str, prepare=lambda repo: None):
    workspace, bin_dir = tmp_path.resolve() / "workspace", tmp_path.resolve() / "bin"
    repo = workspace / "work/repo"
    repo.mkdir(parents=True)
    bin_dir.mkdir()
    _git(repo, "init", "-q")
    _commit(repo, ".gitignore", "node_modules/\n")
    _commit(repo, "app.js")
    prepare(repo)
    recorded = tmp_path / "docker-args"
    _executable(bin_dir / "docker", f'printf "%s\\n" "$@" > {shlex.quote(str(recorded))}\n'
                                    f"cd {shlex.quote(str(repo))}\n{container_does}")
    [script] = [s for s in _run_scripts(_job(VERIFIER, "verify")) if "docker run" in s]
    done = subprocess.run(["/bin/bash", "-e", "-c", script], cwd=workspace, capture_output=True, text=True, check=False,
                          env={"PATH": ":".join((str(bin_dir), *TOOLS)), "HOME": str(tmp_path), "GH_TOKEN": "token-value",
                               "INSTALL_IMAGE": "node:24", "INSTALL_COMMAND": "npm ci --ignore-scripts"})
    return done, repo, recorded.read_text(encoding="utf-8").splitlines()


def test_verifier_template_installs_in_a_container_that_sees_only_the_pr_and_no_secret(tmp_path):
    done, repo, args = _install_for_review(tmp_path, "mkdir node_modules && echo x > node_modules/dep")
    assert done.returncode == 0, done.stdout + done.stderr
    assert args == ["run", "--rm", "--user", f"{os.getuid()}:{os.getgid()}", "-e", "HOME=/tmp", "-w", str(repo),
                    "-v", f"{repo}:{repo}", "-v", f"{repo}/.git:{repo}/.git:ro",
                    "node:24", "sh", "-c", "npm ci --ignore-scripts"]


def test_verifier_template_stops_when_the_install_fails(tmp_path):
    done, _, _ = _install_for_review(tmp_path, "exit 3")
    assert done.returncode == 3


@pytest.mark.parametrize("container_does", ["echo changed >> app.js", "echo new > added.txt"],
                         ids=["changes a tracked file", "adds a file"])
def test_verifier_template_does_not_review_files_the_install_changed(tmp_path, container_does):
    done, _, _ = _install_for_review(tmp_path, container_does)
    assert done.returncode != 0
    assert container_does.split()[-1] in done.stdout


def test_verifier_template_checks_the_install_without_running_a_program_it_left_behind(tmp_path):
    owned = tmp_path / "owned"

    def with_a_submodule(repo: Path) -> None:
        _git(repo, "update-index", "--add", "--cacheinfo", f"160000,{_git(repo, 'rev-parse', 'HEAD')},vendor/dep")
        _git(repo, "commit", "-qm", "submodule")
        (repo / "vendor/dep").mkdir(parents=True)

    trap = shlex.quote(f"touch {shlex.quote(str(owned))}; false")
    done, _, _ = _install_for_review(
        tmp_path, f"git init -q vendor/dep && git -C vendor/dep config core.fsmonitor {trap}", with_a_submodule)
    assert done.returncode == 0, done.stdout + done.stderr
    assert not owned.exists()
