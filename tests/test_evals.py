import os
import subprocess

import pytest

from agentintern import evals, markers
from agentintern.cli import main

BODY = "## Goal\nx\n\n## Acceptance criteria\n- prints a stage field\n- exits 0\n\n## Scope\n- src/a.py\n"


def _git(root, *args, date=None):
    env = {"GIT_COMMITTER_DATE": date, "GIT_AUTHOR_DATE": date} if date else {}
    subprocess.run(["git", "-C", str(root), "-c", "user.email=t@t", "-c", "user.name=t", *args],
                   check=True, capture_output=True, env={**os.environ, **env})


@pytest.fixture
def history(repo):
    _git(repo, "commit", "--allow-empty", "-m", "old", date="2020-01-01T00:00:00Z")
    old = subprocess.run(["git", "-C", str(repo), "rev-parse", "HEAD"], check=True, capture_output=True, text=True).stdout.strip()
    _git(repo, "commit", "--allow-empty", "-m", "future", date="2099-01-01T00:00:00Z")
    _git(repo, "update-ref", "refs/remotes/origin/main", "HEAD")
    return old


def _task(alm, *comments):
    t = alm.create("Add stage", BODY)
    for c in comments:
        alm.comment(t.id, c)
    return t


ROUTINE = markers.marker("classify", verdict="routine", risk="low")


def _case(repo, t):
    return (repo / "evals" / f"{t.id}.md").read_text()


def test_accepted_task_writes_case(cfg, alm, repo, history):
    t = _task(alm, ROUTINE, markers.marker("accept"))
    assert main(["-C", str(repo), "eval", "capture", t.id]) == 0
    text = _case(repo, t)
    assert f'source: "#{t.id}"' in text and "outcome: accepted" in text and f"base: {history}" in text
    assert f"## Spec\n{BODY.strip()}" in text
    assert "prints a stage field" in text and "exits 0" in text


def test_rework_outcome(cfg, alm, repo, history):
    t = _task(alm, ROUTINE, markers.marker("rework"), markers.marker("accept"))
    main(["-C", str(repo), "eval", "capture", t.id])
    assert "outcome: rework" in _case(repo, t)


def test_blocked_outcome_records_category(cfg, alm, repo, history):
    t = _task(alm, markers.marker("pull"), markers.marker("blocked", category="verification"))
    main(["-C", str(repo), "eval", "capture", t.id])
    text = _case(repo, t)
    assert "outcome: blocked" in text and "expected_category: verification" in text


def test_unfinished_task_fails_without_writing(cfg, alm, repo, history, capsys):
    t = _task(alm, ROUTINE, markers.marker("verify", verdict="pass", risk="low"))
    assert main(["-C", str(repo), "eval", "capture", t.id]) == 1
    assert "not finished" in capsys.readouterr().err
    assert not (repo / "evals" / f"{t.id}.md").exists()


def test_existing_case_needs_force(cfg, alm, repo, history, capsys):
    t = _task(alm, ROUTINE, markers.marker("accept"))
    main(["-C", str(repo), "eval", "capture", t.id])
    (repo / "evals" / f"{t.id}.md").write_text("edited")
    assert main(["-C", str(repo), "eval", "capture", t.id]) == 1
    assert _case(repo, t) == "edited"
    assert main(["-C", str(repo), "eval", "capture", t.id, "--force"]) == 0
    assert _case(repo, t) != "edited"


def test_missing_dispatch_signal_fails(cfg, alm, repo, history):
    t = _task(alm, markers.marker("accept"))
    with pytest.raises(RuntimeError, match="dispatch signal"):
        evals.capture(alm, cfg, t.id)


def test_zh_tw_expected_text(cfg, alm, repo, history):
    t = _task(alm, ROUTINE, markers.marker("accept"))
    main(["-C", str(repo), "--language", "zh-TW", "eval", "capture", t.id])
    assert "驗證報告有一條對應的 criterion" in _case(repo, t)
