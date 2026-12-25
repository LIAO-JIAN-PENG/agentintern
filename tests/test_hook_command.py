import json
import os
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
CONFIGS = (ROOT / ".claude/settings.json", ROOT / "plugin/hooks/hooks.json")
HOOKS = {"PreToolUse": "pre-tool-use", "Stop": "stop"}


def command(config: Path, event: str) -> str:
    return json.loads(config.read_text(encoding="utf-8"))["hooks"][event][0]["hooks"][0]["command"]


def install(bin_dir: Path, name: str) -> Path:
    bin_dir.mkdir(parents=True, exist_ok=True)
    fake = bin_dir / "agentintern"
    fake.write_text(f'#!/bin/sh\necho "{name} $*"\ncat\necho "{name} warns" >&2\nexit 2\n')
    fake.chmod(0o755)
    return bin_dir


def git(cwd: Path, *args: str) -> None:
    subprocess.run(["git", "-C", str(cwd), "-c", "user.email=t@t", "-c", "user.name=t", *args], check=True)


def run(event: str, cwd: Path, project: Path | None, *on_path: Path) -> subprocess.CompletedProcess[str]:
    env = {k: v for k, v in os.environ.items() if k != "CLAUDE_PROJECT_DIR"}
    env["PATH"] = os.pathsep.join([*map(str, on_path), "/usr/bin", "/bin"])
    if project:
        env["CLAUDE_PROJECT_DIR"] = str(project)
    return subprocess.run(["/bin/sh", "-c", command(CONFIGS[0], event)], check=False, cwd=cwd, env=env,
                          input='{"tool_name": "Bash"}', capture_output=True, text=True)


@pytest.fixture
def project(tmp_path: Path) -> Path:
    root = tmp_path / "my project"
    (root / "src").mkdir(parents=True)
    git(root, "init", "-q", "-b", "main")
    git(root, "commit", "-q", "--allow-empty", "-m", "init")
    return root


@pytest.mark.parametrize("event", HOOKS)
def test_plugin_and_project_settings_use_the_same_command(event):
    assert command(CONFIGS[0], event) == command(CONFIGS[1], event)


@pytest.mark.parametrize("config", CONFIGS, ids=lambda p: p.name)
def test_both_hooks_differ_only_in_their_name(config):
    assert command(config, "PreToolUse").replace("pre-tool-use", "stop") == command(config, "Stop")


@pytest.mark.parametrize("event", HOOKS)
def test_finds_the_project_venv_and_passes_everything_through(project, event):
    install(project / ".venv/bin", "venv")

    done = run(event, project, project)

    assert done.stdout == f'venv hook {HOOKS[event]}\n{{"tool_name": "Bash"}}'
    assert done.stderr == "venv warns\n"
    assert done.returncode == 2


@pytest.mark.parametrize("event", HOOKS)
def test_prefers_the_one_on_path_over_the_project_venv(project, tmp_path, event):
    install(project / ".venv/bin", "venv")

    done = run(event, project, project, install(tmp_path / "system bin", "path"))

    assert done.stdout.startswith(f"path hook {HOOKS[event]}\n")


@pytest.mark.parametrize(("cwd", "declared"), [("src", "."), ("src", None), (".", "src"), ("src", "src")])
def test_finds_the_venv_from_a_subdirectory(project, cwd, declared):
    install(project / ".venv/bin", "venv")

    done = run("Stop", project / cwd, None if declared is None else project / declared)

    assert done.stdout.startswith("venv hook stop\n")


def test_the_session_directory_venv_wins_over_the_repository_root_one(project):
    install(project / ".venv/bin", "root")
    install(project / "src/.venv/bin", "session")

    done = run("Stop", project, project / "src")

    assert done.stdout.startswith("session hook stop\n")


@pytest.mark.parametrize("declared", [True, False])
def test_finds_the_venv_of_a_directory_outside_git(tmp_path, declared):
    plain = tmp_path / "plain project"
    install(plain / ".venv/bin", "plain")

    done = run("Stop", plain, plain if declared else None)

    assert done.stdout.startswith("plain hook stop\n")


@pytest.mark.parametrize("declared", [True, False])
def test_a_worktree_without_a_venv_uses_the_main_checkout_one(project, tmp_path, declared):
    install(project / ".venv/bin", "main")
    worktree = tmp_path / "a worktree"
    git(project, "worktree", "add", "-q", "-b", "other", str(worktree))

    done = run("Stop", worktree, worktree if declared else None)

    assert done.stdout.startswith("main hook stop\n")


def test_a_worktree_prefers_its_own_venv(project, tmp_path):
    install(project / ".venv/bin", "main")
    worktree = tmp_path / "a worktree"
    git(project, "worktree", "add", "-q", "-b", "other", str(worktree))
    install(worktree / ".venv/bin", "worktree")

    done = run("Stop", worktree, worktree)

    assert done.stdout.startswith("worktree hook stop\n")


@pytest.mark.parametrize("event", HOOKS)
def test_says_the_hook_did_not_run_and_lets_the_work_continue(project, event):
    done = run(event, project, project)

    assert done.returncode == 0
    assert done.stderr == ""
    output = json.loads(done.stdout)
    assert list(output) == ["systemMessage"]
    assert "did not run" in output["systemMessage"]
    assert "Install it on PATH or in the project .venv" in output["systemMessage"]
    assert "pip" not in output["systemMessage"]
    assert "\n" not in output["systemMessage"]
