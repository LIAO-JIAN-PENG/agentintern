import json

import pytest

from agentintern import i18n, task, workflow
from agentintern.cli import main


@pytest.mark.parametrize("keys, expected", [
    ((), "untriaged"),
    (("ready",), "ready"),
    (("rejected", "ready"), "rework"),
    (("in_progress",), "in_progress"),
    (("review",), "review"),
    (("blocked",), "blocked"),
    (("human",), "human"),
    (("hold", "review"), "hold"),
    (("accepted",), "accepted"),
])
def test_flow_state_is_read_from_labels(cfg, keys, expected):
    assert workflow.flow_state(cfg.labels, [cfg.labels[k] for k in keys], "open") == expected


def test_every_flow_state_has_a_display_slot_and_a_name(cfg):
    assert set(workflow.STATE_PRECEDENCE) | {"untriaged", "closed", "missing"} == set(workflow.FLOW_STATES)
    assert all(f"task.state.{s}" in i18n.CATALOGS[i18n.DEFAULT] for s in workflow.FLOW_STATES)


def test_a_closed_task_without_acceptance_is_closed(cfg):
    assert workflow.flow_state(cfg.labels, [], "closed") == "closed"
    assert workflow.flow_state(cfg.labels, [cfg.labels["accepted"]], "closed") == "accepted"


def test_list_shows_open_remote_tasks_with_their_flow_state(cfg, alm):
    ready = alm.create("Ready one", "", [cfg.labels["ready"]])
    closed = alm.create("Old one", "")
    alm.close(closed.id)

    rows = task.board(alm, cfg)

    assert [(r.id, r.state, r.local) for r in rows] == [(ready.id, "ready", None)]


def test_list_attaches_the_local_worktree_of_a_pulled_task(cfg, alm):
    t = alm.create("Pulled task", "")
    r = task.pull(alm, cfg, t.id, me="jpeng")
    (r.worktree / "wip.txt").write_text("x")

    row = task.board(alm, cfg)[0]

    assert row.state == "human"
    assert row.local.branch == r.branch and row.local.dirty and not row.local.handed_off


def test_list_keeps_a_local_folder_whose_remote_task_is_closed(cfg, alm):
    t = alm.create("Done long ago", "")
    task.pull(alm, cfg, t.id, me="jpeng")
    task.done(alm, cfg, t.id, check_push=False)
    alm.close(t.id)

    row = task.board(alm, cfg)[0]

    assert row.id == t.id and row.state == "closed"
    assert row.local.worktree is None and row.local.handed_off


def test_list_marks_a_local_folder_unknown_to_the_alm_as_missing(cfg, alm):
    task.task_dir(cfg, "404").mkdir(parents=True)

    row = task.board(alm, cfg)[0]

    assert (row.id, row.state, row.remote) == ("404", "missing", None)


def test_list_can_show_one_side_only(cfg, alm):
    remote_only = alm.create("Remote only", "")
    pulled = alm.create("Pulled", "")
    task.pull(alm, cfg, pulled.id, me="jpeng")

    assert [r.id for r in task.board(alm, cfg, local=False)] == [remote_only.id, pulled.id]
    assert all(r.local is None for r in task.board(alm, cfg, local=False))
    assert [r.id for r in task.board(alm, cfg, remote=False)] == [pulled.id]


def test_list_filters_by_label_on_both_sides(cfg, alm):
    held = alm.create("Held", "", [cfg.labels["hold"]])
    task.task_dir(cfg, held.id).mkdir(parents=True)
    other = alm.create("Other", "")
    task.task_dir(cfg, other.id).mkdir(parents=True)

    assert [r.id for r in task.board(alm, cfg, label=cfg.labels["hold"])] == [held.id]


def test_cli_list_groups_tasks_by_flow_state(cfg, alm, capsys):
    alm.create("Waiting for review", "", [cfg.labels["review"]])
    alm.create("Nobody looked yet", "")

    assert main(["-C", str(cfg.root), "task", "list"]) == 0

    out = capsys.readouterr().out
    assert out.index("awaiting review") < out.index("not triaged")
    assert "#1  Waiting for review" in out and "#2  Nobody looked yet" in out


def test_cli_list_json_carries_local_state(cfg, alm, capsys):
    t = alm.create("Pulled", "")
    task.pull(alm, cfg, t.id, me="jpeng")

    assert main(["-C", str(cfg.root), "task", "list", "--json"]) == 0

    [row] = json.loads(capsys.readouterr().out)
    assert row["state"] == "human" and row["local"]["branch"] == f"agent/{t.id}-pulled"


def test_cli_list_says_so_when_there_is_nothing(cfg, capsys):
    assert main(["-C", str(cfg.root), "task", "list"]) == 0
    assert "no tasks" in capsys.readouterr().out


def test_cli_show_prints_one_task_with_its_local_state(cfg, alm, capsys):
    t = alm.create("Show me", "the spec body", [cfg.labels["review"]])
    alm.comment(t.id, "a comment")
    task.task_dir(cfg, t.id).mkdir(parents=True)

    assert main(["-C", str(cfg.root), "task", "show", t.id]) == 0

    out = capsys.readouterr().out
    assert "#1 Show me" in out and "awaiting review" in out and "the spec body" in out
    assert "comments: 1" in out and "local" in out


def test_cli_actions_other_than_list_need_a_task(cfg, capsys):
    assert main(["-C", str(cfg.root), "task", "show"]) == 1
    assert "needs a task" in capsys.readouterr().err
