import subprocess
from pathlib import Path

import pytest

from agentintern import scaffold
from agentintern.cli import main


@pytest.fixture
def outside(tmp_path_factory) -> Path:
    return tmp_path_factory.mktemp("outside")


@pytest.mark.parametrize("force", [False, True])
def test_init_leaves_an_external_gitignore_alone(repo, outside, force):
    (outside / "ignore").write_text("mine\n")
    (repo / ".gitignore").symlink_to(outside / "ignore")
    result = scaffold.init(repo, force=force)
    assert (outside / "ignore").read_text() == "mine\n"
    assert result.outside == [".gitignore"]
    assert ".gitignore" not in result.written and "CLAUDE.md" in result.written


def test_init_does_not_create_a_file_outside_the_repo(repo, outside):
    (repo / "CLAUDE.md").symlink_to(outside / "missing.md")
    result = scaffold.init(repo)
    assert not (outside / "missing.md").exists()
    assert result.outside == ["CLAUDE.md"]


def test_force_does_not_overwrite_a_file_outside_the_repo(repo, outside):
    (outside / "notes.md").write_text("mine\n")
    (repo / "CLAUDE.md").symlink_to(outside / "notes.md")
    result = scaffold.init(repo, force=True)
    assert (outside / "notes.md").read_text() == "mine\n"
    assert result.outside == ["CLAUDE.md"]


@pytest.mark.parametrize("linked, refused", [
    (".agentintern", ".agentintern/config.toml"),
    (".github", ".github/ISSUE_TEMPLATE/agent-task.yml"),
])
def test_init_creates_nothing_under_a_directory_outside_the_repo(repo, outside, linked, refused):
    (repo / linked).symlink_to(outside, target_is_directory=True)
    result = scaffold.init(repo, force=True)
    assert list(outside.iterdir()) == []
    assert result.outside == [refused]


def test_init_follows_a_link_that_stays_inside_the_repo(repo):
    (repo / "docs").mkdir()
    (repo / "CLAUDE.md").symlink_to("docs/agents.md")
    result = scaffold.init(repo)
    assert "## Architecture" in (repo / "docs/agents.md").read_text()
    assert "CLAUDE.md" in result.written and result.outside == []


def test_init_command_lists_refused_files_and_fails(repo, outside, capsys):
    (repo / ".gitignore").symlink_to(outside / "ignore")
    assert main(["-C", str(repo), "init"]) == 1
    captured = capsys.readouterr()
    assert "+ CLAUDE.md" in captured.out
    assert ".gitignore: not written" in captured.err


def test_init_keeps_the_local_audit_log_out_of_git(repo):
    scaffold.init(repo)

    ignored = subprocess.run(["git", "-C", str(repo), "check-ignore", "-q", ".agentintern/audit/actions.jsonl"],
                             check=False)

    assert ignored.returncode == 0
