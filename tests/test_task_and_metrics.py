import json
from datetime import UTC, datetime, timedelta

import pytest

from agentintern import config, metrics, reports, task
from agentintern.alm import Comment, GitHubALM, Task

PLAN = """\
# Plan

## Subtasks

### Add --json output
#### Acceptance criteria
- output contains a stage field
#### Scope
- src/agentintern/audit.py

### Redesign the login flow
#### Acceptance criteria
- a better user experience
"""


def test_pull_dispatch_done_roundtrip(cfg, alm):
    t = alm.create("Big task", "## Acceptance criteria\n- many things", ["agent:blocked"])
    alm.comment(t.id, reports.render(reports.validate(dict(reports.BLOCKED_EXAMPLE))))

    r = task.pull(alm, cfg, t.id, me="jpeng")
    assert r.worktree.exists() and r.branch == f"agent/{t.id}-big-task"
    assert r.reports == 1
    got = alm.get(t.id)
    assert "agent:human-takeover" in got.labels and "agent:blocked" not in got.labels
    assert "jpeng" in got.assignees

    (r.dir / "plan.md").write_text(PLAN)
    items = task.dispatch(alm, cfg, t.id, repo_stage="S2")
    assert [i.verdict for i in items] == ["routine", "complex"]
    child = alm.get(items[0].task_id)
    assert "agent-ready" in child.labels and f"Parent: #{t.id}" in child.body
    assert "agent-ready" not in alm.get(items[1].task_id).labels

    f = task.done(alm, cfg, t.id, check_push=False)
    assert f.exists() and not r.worktree.exists()
    assert "agent:review" in alm.get(t.id).labels


def test_task_done_from_inside_the_worktree_uses_the_main_repo(cfg, alm):
    t = alm.create("Inside worktree", "")
    r = task.pull(alm, cfg, t.id, me="me")
    inner = config.load(r.worktree)
    assert inner.root == r.worktree

    f = task.done(alm, inner, t.id, check_push=False)
    assert f == cfg.root / f".agentintern/tasks/{t.id}/handoff.md" and f.exists()
    assert not r.worktree.exists()


def test_task_done_from_inside_the_worktree_rejects_unpushed_work(cfg, alm):
    t = alm.create("Inside worktree", "")
    r = task.pull(alm, cfg, t.id, me="me")
    inner = config.load(r.worktree)

    (r.worktree / "new.txt").write_text("x")
    with pytest.raises(RuntimeError, match="uncommitted"):
        task.done(alm, inner, t.id)

    task.git(r.worktree, "add", "new.txt")
    task.git(r.worktree, "-c", "user.email=t@t", "-c", "user.name=t", "commit", "-q", "-m", "x")
    with pytest.raises(RuntimeError, match="not pushed"):
        task.done(alm, inner, t.id)
    assert r.worktree.exists()


def test_branch_name_carries_a_slug_of_the_title():
    assert task.branch_for("#12", "Audit --evidence: check CI runs!") == "agent/12-audit-evidence-check-ci-runs"
    assert task.branch_for("12", "One two three four five six seven") == "agent/12-one-two-three-four-five"


def test_branch_name_without_an_ascii_title_is_the_bare_issue():
    assert task.branch_for("12", "中文標題") == "agent/12"
    assert task.branch_for("12") == "agent/12"


def test_pull_and_done_reuse_the_existing_branch_of_the_issue(cfg, alm):
    t = alm.create("Brand new title", "")
    task.git(cfg.root, "branch", f"agent/{t.id}0-another-issue")
    task.git(cfg.root, "branch", f"agent/{t.id}-named-by-the-agent")
    r = task.pull(alm, cfg, t.id, me="me")
    assert r.branch == f"agent/{t.id}-named-by-the-agent"
    handoff = task.done(alm, cfg, t.id, check_push=False).read_text()
    assert f"agent/{t.id}-named-by-the-agent" in handoff


def test_worktreeinclude_copies_env(cfg, alm):
    (cfg.root / ".worktreeinclude").write_text(".env\n")
    (cfg.root / ".env").write_text("SECRET=1")
    t = alm.create("x", "")
    r = task.pull(alm, cfg, t.id, me="me")
    assert (r.worktree / ".env").read_text() == "SECRET=1"


def _t(i, labels, comments=(), created=None, closed=None, updated=None):
    now = datetime.now(UTC)
    iso = lambda d: d.strftime("%Y-%m-%dT%H:%M:%SZ") if d else ""
    return Task(id=str(i), title="t", labels=list(labels),
                created_at=iso(created or now - timedelta(days=1)), closed_at=iso(closed),
                updated_at=iso(updated or now),
                comments=[Comment("bot", c, "", source="member") for c in comments])


def test_metrics_count_delivery_and_read_legacy_zh_tw_markers(cfg):
    now = datetime.now(UTC)
    ts = [
        _t(1, ["agent:accepted"], created=now - timedelta(hours=10), closed=now),
        _t(2, ["agent:accepted"], ["<!-- agentintern:rework -->", "/intervention 30m"]),
        _t(3, ["agent:blocked"], ["<!-- agentintern:blocked category=驗證 -->", "/介入 1 小時"]),
        _t(4, ["agent:in-progress"], updated=now - timedelta(hours=9)),
        _t(5, ["bug"]),
    ]
    m = metrics.compute(ts, cfg, days=7)
    assert m.dispatched == 4 and m.accepted == 2 and m.blocked == 1
    assert m.first_pass_rate == 0.5
    assert m.blocked_by_category == {"verification": 1}
    assert m.stuck == ["4"]
    assert m.intervention_min_avg == 45.0
    assert m.lead_time_h_median == 10.0
    md = metrics.weekly(m, "S2", "S3", ["verification"], "demo", "2026-W50")
    assert "First pass    50%" in md and "verification 1" in md


def test_github_adapter_uses_gh_cli():
    calls = []

    def fake(args, stdin):
        calls.append((args, stdin))
        if args[:2] == ["issue", "view"]:
            return json.dumps({"number": 7, "title": "T", "body": "b", "labels": [{"name": "agent-ready"}],
                               "state": "OPEN", "assignees": []})
        if args[:2] == ["api", "--paginate"]:
            return json.dumps({"user": {"login": "bot"}, "body": "hi", "created_at": "2026-12-01T00:00:00Z"})
        if args[:2] == ["issue", "create"]:
            return "https://github.com/o/r/issues/8\n"
        return ""

    gh = GitHubALM("o/r", runner=fake)
    t = gh.get("#7")
    assert t.id == "7" and t.labels == ["agent-ready"] and t.state == "open" and t.comments[0].author == "bot"
    assert gh.create("x", "body", ["agent-ready"]).id == "8"
    gh.comment("7", "hello")
    assert calls[-1] == (["issue", "comment", "7", "-R", "o/r", "--body-file", "-"], "hello")


def test_metrics_do_not_count_tasks_classify_rejected_as_dispatched(cfg):
    complex_marker = "<!-- agentintern:classify verdict=complex risk=high -->"
    routine_marker = "<!-- agentintern:classify verdict=routine risk=low -->"
    rejected = _t(1, [], [complex_marker])
    running = _t(2, ["agent:in-progress"], [routine_marker])
    m = metrics.compute([rejected, running], cfg, days=7)
    assert m.dispatched == 1 and m.in_progress == 1


def test_metrics_do_not_count_routine_classified_only_tasks_as_dispatched(cfg):
    routine_marker = "<!-- agentintern:classify verdict=routine risk=low -->"
    classified_only = _t(1, ["agent:hold"], [routine_marker])
    signalled = [
        _t(2, [], [routine_marker, "<!-- agentintern:auto-dispatch risk=low -->"]),
        _t(3, [], [routine_marker, "<!-- agentintern:pull -->"]),
        _t(4, [], [routine_marker, "<!-- agentintern:verify -->"]),
        _t(5, [], [routine_marker, "<!-- agentintern:blocked category=verification -->"]),
    ]
    assert metrics.compute([classified_only], cfg, days=7).dispatched == 0
    assert metrics.compute(signalled, cfg, days=7).dispatched == 4


def test_metrics_count_one_rework_per_marker_whatever_the_labels(cfg):
    ts = [_t(1, ["agent:review", "agent:rework"], ["<!-- agentintern:rework -->"])]
    assert metrics.compute(ts, cfg, days=7).rework == 1


def _at(minutes: int, body: str) -> Comment:
    base = datetime(2026, 1, 1, tzinfo=UTC)
    return Comment("u", body, (base + timedelta(minutes=minutes)).isoformat(), source="member")


def _intervention_task(*comments: Comment) -> Task:
    t = _t(1, ["agent:review"])
    t.comments = list(comments)
    return t


def test_intervention_minutes_from_pull_to_handoff():
    t = _intervention_task(_at(0, "<!-- agentintern:pull -->"), _at(25, "<!-- agentintern:handoff -->"))
    assert metrics.intervention_minutes(t) == 25


def test_intervention_minutes_sum_pairs_and_skip_unfinished_pull():
    t = _intervention_task(
        _at(0, "<!-- agentintern:pull -->"),
        _at(10, "<!-- agentintern:handoff -->"),
        _at(60, "<!-- agentintern:pull -->"),
        _at(80, "<!-- agentintern:handoff -->"),
        _at(120, "<!-- agentintern:pull -->"),
    )
    assert metrics.intervention_minutes(t) == 30


def test_intervention_minutes_add_manual_comments():
    t = _intervention_task(
        _at(0, "<!-- agentintern:pull -->"),
        _at(10, "<!-- agentintern:handoff -->"),
        _at(20, "/intervention 5m"),
    )
    assert metrics.intervention_minutes(t) == 15


def test_touch_count_counts_accept_rework_and_pull():
    t = _intervention_task(
        _at(0, "<!-- agentintern:pull -->"),
        _at(5, "<!-- agentintern:handoff -->"),
        _at(10, "<!-- agentintern:rework -->"),
        _at(20, "<!-- agentintern:accept -->"),
    )
    assert metrics.touch_count(t) == 3


def test_review_wait_sums_each_report_to_decision():
    t = _intervention_task(
        _at(0, "<!-- agentintern:verify verdict=pass risk=low -->"),
        _at(120, "<!-- agentintern:rework -->"),
        _at(180, "<!-- agentintern:verify verdict=pass risk=low -->"),
        _at(240, "<!-- agentintern:accept -->"),
        _at(300, "<!-- agentintern:accept -->"),
    )
    assert metrics.review_wait_hours(t) == 3.0


def test_weekly_reports_touches_and_review_wait(cfg):
    t = _intervention_task(
        _at(0, "<!-- agentintern:verify verdict=pass risk=low -->"),
        _at(60, "<!-- agentintern:accept -->"),
    )
    m = metrics.compute([t], cfg, days=7, now=datetime.fromisoformat(t.comments[0].created_at) + timedelta(hours=2))
    assert m.touches_avg == 1.0 and m.review_wait_h_median == 1.0
    assert "Touches       avg 1.0 / task" in metrics.weekly(m, "S2", "S3", [], "demo", "2026-W50")


def test_parse_subtasks_stop_at_the_next_section():
    plan = (
        "# Plan\n\n## Subtasks\n\n### First\n#### Scope\n- a\n\n### Second\n#### Scope\n- b\n\n"
        "## Later\nafter the merge, dispatch more\n"
    )
    got = task.parse_subtasks(plan)
    assert [title for title, _ in got] == ["First", "Second"]
    assert all("Later" not in body and "after the merge" not in body for _, body in got)
    assert "## Scope" in got[0][1] and "####" not in got[0][1]


def test_blocked_by_category_counts_tasks_not_reports(cfg):
    env = "<!-- agentintern:blocked category=environment -->"
    perm = "<!-- agentintern:blocked category=permission -->"
    ts = [_t(1, ["agent:blocked"], [env, env]), _t(2, ["agent:blocked"], [env, perm])]
    m = metrics.compute(ts, cfg, days=7)
    assert m.blocked == 2
    assert m.blocked_by_category == {"environment": 2, "permission": 1}
    assert all(n <= m.blocked for n in m.blocked_by_category.values())

    single = metrics.compute([ts[0]], cfg, days=7)
    assert single.blocked == 1 and single.blocked_by_category == {"environment": 1}


def _model_task(i, model, reworked):
    comments = [f"<!-- agentintern:usage model={model} -->"]
    if reworked:
        comments.append("<!-- agentintern:rework -->")
    return _t(i, ["agent:accepted"], comments)


def test_first_pass_rate_is_grouped_by_the_model_of_the_last_usage(cfg):
    old = _t(1, ["agent:accepted"], ["<!-- agentintern:usage model=opus -->",
                                      "<!-- agentintern:usage model=sonnet -->"])
    ts = [old, _model_task(2, "sonnet", True), _model_task(3, "opus", False), _model_task(4, "opus", True)]
    m = metrics.compute(ts, cfg, days=7)
    assert m.first_pass_rate_by_model == {"opus": 0.5, "sonnet": 0.5}
    assert m.to_dict()["first_pass_rate_by_model"] == m.first_pass_rate_by_model
    assert "By model      opus 50% (1 / 2) | sonnet 50% (1 / 2)" in metrics.weekly(m, "S2", "S3", [], "demo", "2026-W50")


def test_weekly_shows_a_dash_without_usage(cfg):
    m = metrics.compute([_t(1, ["agent:accepted"])], cfg, days=7)
    assert m.first_pass_rate_by_model == {}
    assert "By model      —" in metrics.weekly(m, "S2", "S3", [], "demo", "2026-W50")


@pytest.mark.parametrize("milestone", ["v0.2", ""])
def test_dispatch_children_inherit_parent_milestone(cfg, alm, milestone):
    parent = alm.create("Parent", "## Acceptance criteria\n- many", milestone=milestone)
    pulled = task.pull(alm, cfg, parent.id, me="jpeng")
    (pulled.dir / "plan.md").write_text(PLAN)
    items = task.dispatch(alm, cfg, parent.id, repo_stage="S2")
    assert len(items) == 2
    assert [alm.get(i.task_id).milestone for i in items] == [milestone, milestone]


def _usage_comment(minutes: int, model: str, cost: str) -> Comment:
    body = f"<!-- agentintern:usage model={model} input_tokens=10 output_tokens=5 cost_usd={cost} duration_s=2 -->"
    return _at(minutes, body)


def test_cost_per_accepted_sums_usage_and_takes_latest_model(cfg, alm):
    t = alm.create("t", "", labels=["agent:accepted"])
    alm.comment(t.id, "<!-- agentintern:usage model=old cost_usd=0.5 -->")
    alm.comment(t.id, "<!-- agentintern:usage model=new cost_usd=0.25 -->")
    m = metrics.compute([alm.get(t.id)], cfg, days=7)
    assert m.task_usage[0].cost_usd == 0.75 and m.task_usage[0].model == "new"
    assert m.cost_per_accepted_usd == 0.75


def test_cost_per_accepted_orders_by_comment_time_and_exposes_json_fields(cfg):
    t = _t(1, ["agent:accepted"])
    t.comments = [_usage_comment(5, "late", "0.25"), _usage_comment(1, "early", "0.5")]
    m = metrics.compute([t], cfg, days=7)
    assert m.to_dict()["task_usage"] == [
        {"id": "1", "model": "late", "tokens": 30, "cost_usd": 0.75, "duration_s": 4.0}]
    assert m.to_dict()["cost_per_accepted_usd"] == 0.75


def test_cost_per_accepted_is_a_dash_without_usage(cfg):
    m = metrics.compute([_t(1, ["agent:accepted"])], cfg, days=7)
    assert m.cost_per_accepted_usd is None
    assert "Cost/accepted —" in metrics.weekly(m, "S2", "S3", [], "demo", "2026-W50")


def test_weekly_shows_numerators_and_denominators_for_partial_usage(cfg):
    with_usage = _t(1, ["agent:accepted"], ["<!-- agentintern:usage model=opus cost_usd=0.5 -->"])
    without = _t(2, ["agent:accepted"])
    m = metrics.compute([with_usage, without], cfg, days=7)
    d = m.to_dict()
    assert (d["first_pass"], d["accepted_with_cost"]) == (2, 1)
    assert d["first_pass_by_model"] == {"opus": 1} and d["accepted_by_model"] == {"opus": 1}
    md = metrics.weekly(m, "S2", "S3", [], "demo", "2026-W50")
    assert "Cost/accepted $0.5 (1 / 2 accepted tasks with usage)" in md
    assert "By model      opus 100% (1 / 1)" in md
    assert "First pass    100% (2 / 2)" in md


def test_weekly_keeps_dashes_without_any_usage_counts(cfg):
    m = metrics.compute([], cfg, days=7)
    md = metrics.weekly(m, "S2", "S3", [], "demo", "2026-W50")
    assert "Cost/accepted —" in md and "By model      —" in md and "First pass    —" in md
