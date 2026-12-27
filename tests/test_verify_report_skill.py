import re
import subprocess
import textwrap
from pathlib import Path

import pytest

SKILL = (Path(__file__).parents[1] / "plugin/skills/verify-report/SKILL.md").read_text(encoding="utf-8")


def _change_commands() -> str:
    return textwrap.dedent(re.search(r"^ *```sh\n(.*?)^ *```$", SKILL, re.MULTILINE | re.DOTALL).group(1))


def _git(repo: Path, *args: str) -> None:
    subprocess.run(["git", "-C", str(repo), "-c", "user.name=t", "-c", "user.email=t@t", *args], check=True, capture_output=True)


def _commit(repo: Path, name: str) -> None:
    (repo / name).write_text("x\n", encoding="utf-8")
    _git(repo, "add", name)
    _git(repo, "commit", "-m", name)


def _task_branch(tmp_path: Path, default: str) -> Path:
    upstream, clone = tmp_path / "upstream", tmp_path / "clone"
    upstream.mkdir()
    _git(upstream, "init", "-b", default)
    _commit(upstream, "old.txt")
    subprocess.run(["git", "clone", str(upstream), str(clone)], check=True, capture_output=True)
    _git(clone, "switch", "-c", "agent/1-x")
    _commit(clone, "new.txt")
    return clone


def _run(repo: Path) -> subprocess.CompletedProcess:
    return subprocess.run(["/bin/sh", "-c", _change_commands()], cwd=repo, capture_output=True, text=True, check=False)


@pytest.mark.parametrize("default", ["main", "master", "release/2.x"])
def test_change_is_measured_against_the_default_branch(tmp_path, default):
    done = _run(_task_branch(tmp_path, default))
    assert done.returncode == 0, done.stderr
    assert "new.txt" in done.stdout and "old.txt" not in done.stdout


def test_change_is_measured_when_the_checkout_did_not_record_the_default_branch(tmp_path):
    repo = _task_branch(tmp_path, "master")
    _git(repo, "remote", "set-head", "origin", "--delete")
    done = _run(repo)
    assert done.returncode == 0, done.stderr
    assert "new.txt" in done.stdout and "old.txt" not in done.stdout


def test_an_unreadable_default_branch_stops_instead_of_guessing(tmp_path):
    repo = _task_branch(tmp_path, "main")
    _git(repo, "remote", "set-head", "origin", "--delete")
    _git(repo, "remote", "set-url", "origin", str(tmp_path / "gone"))
    done = _run(repo)
    assert done.returncode != 0
    assert "default branch unknown" in done.stderr
    assert not done.stdout


def test_the_skill_says_what_to_do_when_the_default_branch_is_unknown():
    assert any("default branch unknown" in line and "anomalies" in line for line in SKILL.splitlines())
    assert "origin/main" not in SKILL
