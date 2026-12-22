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


def _pulled(alm, cfg, title, close=True):
    t = alm.create(title, "")
    r = task.pull(alm, cfg, t.id, me="jpeng")
    if close:
        alm.close(t.id)
    return t, r


def test_clean_removes_closed_task_folder_and_worktree(cfg, alm):
    t, r = _pulled(alm, cfg, "Finished")

    items = task.clean(alm, cfg)

    assert [(i.id, i.action) for i in items] == [(t.id, "remove")]
    assert not r.dir.exists()
    assert str(r.worktree) not in task.git(cfg.root, "worktree", "list")


def test_clean_keeps_open_missing_and_dirty_tasks(cfg, alm):
    open_t, open_r = _pulled(alm, cfg, "Still open", close=False)
    dirty_t, dirty_r = _pulled(alm, cfg, "Dirty")
    dirty_id = dirty_t.id
    (dirty_r.worktree / "wip.txt").write_text("x")
    ghost = task.task_dir(cfg, "999")
    ghost.mkdir(parents=True)

    items = {i.id: i for i in task.clean(alm, cfg)}

    assert items[open_t.id].reason == "open" and open_r.dir.exists()
    assert items["999"].reason == "missing" and ghost.exists()
    assert items[dirty_id].reason == "dirty" and dirty_r.dir.exists()


def test_clean_dry_run_deletes_nothing(cfg, alm):
    t, r = _pulled(alm, cfg, "Finished")

    items = task.clean(alm, cfg, dry_run=True)

    assert items[0].action == "remove" and r.dir.exists() and r.worktree.exists()


def test_clean_cli_reports_each_outcome(cfg, alm, monkeypatch, capsys):
    t, _ = _pulled(alm, cfg, "Finished")
    monkeypatch.chdir(cfg.root)

    assert main(["task", "clean", "--dry-run"]) == 0
    assert f"#{t.id}" in capsys.readouterr().out
    assert main(["task", "clean"]) == 0
    assert main(["task", "clean"]) == 0
    assert capsys.readouterr().out.strip().endswith(i18n.t("en", "task.clean.empty"))


def test_clean_only_given_tasks(cfg, alm):
    a, ra = _pulled(alm, cfg, "First")
    b, rb = _pulled(alm, cfg, "Second")

    items = task.clean(alm, cfg, only=[f"#{a.id}"])

    assert [(i.id, i.action) for i in items] == [(a.id, "remove")]
    assert not ra.dir.exists() and rb.dir.exists()


def test_clean_only_keeps_open_and_skips_not_local(cfg, alm):
    t, r = _pulled(alm, cfg, "Still open", close=False)

    items = {i.id: i for i in task.clean(alm, cfg, only=[t.id, "777"])}

    assert items[t.id].reason == "open" and r.dir.exists()
    assert items["777"].reason == "not_local"


def test_clean_only_dry_run_and_cli(cfg, alm, monkeypatch, capsys):
    t, r = _pulled(alm, cfg, "Finished")
    monkeypatch.chdir(cfg.root)

    assert main(["task", "clean", f"#{t.id}", "888", "--dry-run"]) == 0
    out = capsys.readouterr().out
    assert f"#{t.id}" in out and "#888" in out and r.dir.exists()
    assert main(["task", "clean", t.id]) == 0
    assert not r.dir.exists()


def test_clean_skips_a_locked_worktree_and_cleans_the_rest(cfg, alm):
    first, rf = _pulled(alm, cfg, "First")
    locked, rl = _pulled(alm, cfg, "Locked")
    last, rt = _pulled(alm, cfg, "Last")
    task.git(cfg.root, "worktree", "lock", str(rl.worktree))

    items = {i.id: i for i in task.clean(alm, cfg)}

    assert (items[locked.id].action, items[locked.id].reason) == ("skip", "locked")
    assert items[first.id].action == items[last.id].action == "remove"
    assert rl.worktree.exists() and not rf.dir.exists() and not rt.dir.exists()
    assert "locked" in task.git(cfg.root, "worktree", "list", "--porcelain")


def test_clean_cli_reports_a_locked_worktree_with_a_nonzero_exit(cfg, alm, monkeypatch, capsys):
    done, _ = _pulled(alm, cfg, "Finished")
    locked, rl = _pulled(alm, cfg, "Locked")
    task.git(cfg.root, "worktree", "lock", str(rl.worktree))
    monkeypatch.chdir(cfg.root)

    assert main(["task", "clean"]) == 1

    out = capsys.readouterr().out
    assert f"removed #{done.id}" in out
    assert i18n.t("en", "task.clean.skipped", task=locked.id, reason=i18n.t("en", "task.clean.reason.locked")) in out
