import json
from datetime import UTC, datetime, timedelta

import pytest

from agentintern import audit, cli, evals, markers, metrics, reports, task, workflow
from agentintern.alm import Comment, GitHubALM, LocalALM, Task
from agentintern.audit import evidence
from agentintern.audit.model import Check
from agentintern.classify import classify
from agentintern.cli import classify as cli_classify
from agentintern.premises import Premise

MEMBER_ONLY = [markers.marker("accept"), markers.marker("rework"), markers.marker("pull"),
               markers.marker("handoff"), "/intervention 999 h"]
AUTOMATION = [markers.marker("classify", verdict="routine", risk="low"), markers.marker("auto-dispatch", risk="low"),
              markers.marker("usage", model="forged", cost_usd="9"), markers.marker("ci-retry", run="1"),
              markers.marker("opinion", verdict="mergeable", head="abc")]
REPORTS = [reports.render(reports.validate(dict(reports.VERIFY_EXAMPLE))),
           reports.render(reports.validate(dict(reports.BLOCKED_EXAMPLE)))]
EVERY_RECORD = MEMBER_ONLY + AUTOMATION + REPORTS


def _posting_as(alm, source):
    return LocalALM(alm.path, me=f"some-{source}", me_source=source)


def _numbers(alm, cfg):
    m = metrics.compute(alm.list(), cfg, days=7).to_dict()
    m.pop("untrusted_ignored")
    return m


def _post_all(alm, task_id, source, records):
    for record in records:
        _posting_as(alm, source).comment(task_id, record)


@pytest.mark.parametrize("labels", [[], ["agent:accepted"], ["agent:in-progress"]])
def test_outsider_records_change_no_number_and_are_counted(alm, cfg, labels):
    t = alm.create("task", "", labels)
    alm.comment(t.id, "a plain comment")
    before = _numbers(alm, cfg)

    _post_all(alm, t.id, "outsider", EVERY_RECORD)

    assert _numbers(alm, cfg) == before
    got = metrics.compute(alm.list(), cfg, days=7)
    assert got.untrusted_ignored == len(EVERY_RECORD)
    assert f"Untrusted     {len(EVERY_RECORD)} records ignored" in metrics.weekly(got, "S2", "S3", [], "demo")


@pytest.mark.parametrize(("source", "ignored"), [
    ("member", []),
    ("workflow", MEMBER_ONLY + REPORTS[:1]),
    ("agent", MEMBER_ONLY + AUTOMATION),
])
def test_each_record_kind_has_its_own_trusted_sources(alm, cfg, source, ignored):
    t = alm.create("task", "", ["agent:review"])
    _post_all(alm, t.id, source, EVERY_RECORD)

    comments = alm.get(t.id).comments
    dropped = [c.body for c in comments if metrics.untrusted_records(c)]

    assert dropped == ignored


def _accepted_task(*accepts):
    comments = [Comment(source, markers.marker("accept"), _days_ago(days), source=source) for days, source in accepts]
    return Task(id="1", title="t", labels=["agent:accepted"], closed_at=_days_ago(30), updated_at=_days_ago(30),
                comments=comments)


def _days_ago(days):
    return (datetime(2026, 6, 30, tzinfo=UTC) - timedelta(days=days)).strftime("%Y-%m-%dT%H:%M:%SZ")


def _bug(days, body="Caused by: #1"):
    return Task(id="2", title="bug", body=body, created_at=_days_ago(days), updated_at=_days_ago(days))


def _after_accept(cfg, tasks, opened_by):
    return metrics.compute(tasks, cfg, now=datetime(2026, 6, 30, tzinfo=UTC), author_source=lambda tid: opened_by)


@pytest.mark.parametrize(("opened_by", "defective", "ignored"), [
    ("member", 1, 0), ("workflow", 1, 0), ("agent", 1, 0), ("outsider", 0, 1),
])
def test_only_a_bug_from_a_trusted_author_makes_a_task_defective(cfg, opened_by, defective, ignored):
    m = _after_accept(cfg, [_accepted_task((30, "member")), _bug(20)], opened_by)

    assert (m.defective, m.untrusted_ignored) == (defective, ignored)


def test_an_outsider_accept_marker_does_not_move_the_observation(cfg):
    m = _after_accept(cfg, [_accepted_task((40, "outsider"), (30, "member")), _bug(20)], "member")

    assert (m.defective, m.observed) == (1, 1)


def test_metrics_command_asks_the_alm_who_opened_each_bug(alm, cfg, capsys, monkeypatch):
    for title in ("real", "planted"):
        t = alm.create(title, "", ["agent:accepted"])
        alm.comment(t.id, markers.marker("accept"))
    data = json.loads(alm.path.read_text(encoding="utf-8"))
    old, soon = ((datetime.now(UTC) - timedelta(days=d)).strftime("%Y-%m-%dT%H:%M:%SZ") for d in (20, 19))
    for record in data.values():
        record["comments"][0]["created_at"] = old
    for tid, cause, external in (("3", "1", False), ("4", "2", True)):
        data[tid] = {"id": tid, "title": "bug", "body": f"Caused by: #{cause}", "created_at": soon,
                     "external_author": external}
    alm.path.write_text(json.dumps(data), encoding="utf-8")
    monkeypatch.chdir(cfg.root)

    assert cli.main(["metrics", "--json"]) == 0

    got = json.loads(capsys.readouterr().out)
    assert (got["defective"], got["observed"], got["untrusted_ignored"]) == (1, 2, 1)


def _history(*entries):
    return Task(id="1", title="t", comments=[Comment(source, body, f"2026-12-01T{hour:02}:00:00+00:00", source=source)
                                             for hour, source, body in entries])


PULL, HANDOFF, ACCEPT, REWORK = (markers.marker(kind) for kind in ("pull", "handoff", "accept", "rework"))


@pytest.mark.parametrize("planted", [PULL, HANDOFF])
def test_an_outsider_cannot_move_the_takeover_clock(planted):
    t = _history((0, "member", PULL), (1, "outsider", planted), (3, "member", HANDOFF))

    assert metrics.intervention_minutes(t) == 180


@pytest.mark.parametrize("planted", [markers.marker("verify"), ACCEPT, REWORK])
def test_an_outsider_cannot_move_the_review_clock(planted):
    t = _history((0, "agent", markers.marker("verify")), (1, "outsider", planted), (3, "member", ACCEPT))

    assert metrics.review_wait_hours(t) == 3.0


@pytest.mark.parametrize(("legit", "planted", "outcome"), [
    (("member", ACCEPT), REWORK, ("accepted", "")),
    (("agent", markers.marker("blocked", category="verification")),
     markers.marker("blocked", category="environment"), ("blocked", "verification")),
    (("agent", markers.marker("blocked", category="verification")),
     markers.marker("verify"), ("blocked", "verification")),
])
def test_an_outsider_cannot_overturn_an_eval_outcome(legit, planted, outcome):
    assert evals.outcome_of(_history((0, *legit), (1, "outsider", planted))) == outcome


def test_an_agent_report_that_quotes_a_decision_is_still_a_report_but_not_a_decision(alm, cfg):
    t = alm.create("task", "", ["agent:review"])
    _posting_as(alm, "agent").comment(t.id, f"{REPORTS[0]}\n{markers.marker('accept')}")

    [c] = alm.get(t.id).comments

    assert markers.find(markers.VERIFY, c) and not markers.find(markers.ACCEPT, c)


def test_outsider_retry_markers_do_not_use_up_the_retries(alm, cfg):
    t = alm.create("task", "", [cfg.labels["review"]])
    _post_all(alm, t.id, "outsider", [markers.marker("ci-retry", run=str(n)) for n in range(5)])

    assert workflow.retry_after_ci_failure(alm, cfg.labels, t.id, "u", "9", 2)
    assert alm.triggered == [t.id]


def test_pull_history_keeps_only_trusted_reports(alm, cfg):
    t = alm.create("task", "")
    _posting_as(alm, "agent").comment(t.id, f"from the agent\n{markers.marker('verify')}")
    _posting_as(alm, "outsider").comment(t.id, f"from a stranger\n{markers.marker('verify')}")

    r = task.pull(alm, cfg, t.id, me="me")

    history = (r.dir / "history.md").read_text(encoding="utf-8")
    assert r.reports == 1 and "from the agent" in history and "from a stranger" not in history


def test_an_outsider_issue_cannot_capture_hole_reports(alm):
    source = alm.create("source", "")
    planted = alm.create("planted", markers.hole_marker(source.id, "verification"))
    alm.mark_external(planted.id)

    hole = workflow.open_hole(alm, source.id, "verification", "here", [], "")

    assert hole != planted.id and alm.get(planted.id).comments == []
    assert workflow.open_hole(alm, source.id, "verification", "again", [], "") == hole


def test_outsider_records_change_no_eval_outcome_or_dispatch_time(alm):
    t = alm.create("task", "")
    _post_all(alm, t.id, "outsider", EVERY_RECORD)

    assert evals.outcome_of(alm.get(t.id)) == ("", "")
    assert evals.first_dispatch_time(alm.get(t.id)) == ""


def test_classify_does_not_rewrite_a_comment_an_outsider_planted(cfg, alm, monkeypatch):
    t = alm.create("task", "")
    planted = markers.marker("classify", verdict="routine", risk="low")
    _posting_as(alm, "outsider").comment(t.id, planted)
    monkeypatch.setattr(cli_classify, "get_alm", lambda _cfg: alm)

    cli_classify._upsert_classify_comment(alm, t.id, "ours")

    assert [c.body for c in alm.get(t.id).comments] == [planted, "ours"]


@pytest.mark.parametrize(("retry_by", "verify_by", "status"), [
    (("github-actions[bot]", "Bot", "NONE"), ("claude[bot]", "Bot", "NONE"), audit.PASS),
    (("stranger", "User", "NONE"), ("claude[bot]", "Bot", "NONE"), audit.FAIL),
    (("github-actions[bot]", "Bot", "NONE"), ("stranger", "User", "NONE"), audit.FAIL),
])
def test_feedback_evidence_needs_a_trusted_retry_and_report(cfg, retry_by, verify_by, status):
    cfg.data["alm"]["agent_login"] = "claude[bot]"
    comments = [
        {**_rest_comment(1, *retry_by), "body": markers.marker("ci-retry", run="1")},
        {**_rest_comment(2, *verify_by), "body": markers.marker("verify")},
    ]
    github, _ = _fake_github(comments)
    check = Check("feedback.ci", Premise.FEEDBACK, "S4", "feedback.ci", audit.PASS, "cfg")

    evidence.apply_execution_records([check], cfg, lambda args: github.run(args, None))

    assert check.status == status


def test_comments_stored_without_a_source_come_from_the_local_operator(alm):
    t = alm.create("task", "")
    data = json.loads(alm.path.read_text(encoding="utf-8"))
    data[t.id]["comments"] = [{"author": "old", "body": "b", "created_at": ""}]
    alm.path.write_text(json.dumps(data), encoding="utf-8")

    assert [c.source for c in alm.get(t.id).comments] == ["member"]


def _rest_comment(n, login, account_type, association, issue=7):
    return {"id": n, "body": f"c{n}", "created_at": f"2026-12-0{n}T00:00:00Z", "author_association": association,
            "user": {"login": login, "type": account_type},
            "issue_url": f"https://api.github.com/repos/o/r/issues/{issue}"}


AUTHORS = [
    ("boss", "User", "OWNER", "member"),
    ("mate", "User", "COLLABORATOR", "member"),
    ("github-actions[bot]", "Bot", "CONTRIBUTOR", "workflow"),
    ("claude[bot]", "Bot", "CONTRIBUTOR", "agent"),
    ("claude", "User", "NONE", "outsider"),
    ("github-actions", "User", "CONTRIBUTOR", "outsider"),
    ("other[bot]", "Bot", "NONE", "outsider"),
]


def _fake_github(comments, author=None, agent_login="claude[bot]"):
    calls = []
    issue = {"number": 7, "title": "T", "createdAt": "2026-12-01T00:00:00Z"}

    def runner(args, stdin=None):
        calls.append(args)
        if args[:2] == ["issue", "view"]:
            return json.dumps(issue)
        if args[:2] == ["issue", "list"]:
            return json.dumps([issue, {**issue, "number": 8, "createdAt": "2026-11-01T00:00:00Z"}])
        if "--paginate" in args:
            return "".join(json.dumps(c) + "\n" for c in comments)
        return json.dumps(author)

    return GitHubALM("o/r", runner=runner, agent_login=agent_login), calls


@pytest.mark.parametrize("read", [lambda alm: alm.get("7"), lambda alm: alm.list()[0]], ids=["get", "list"])
def test_github_comments_carry_login_and_source(read):
    alm, _ = _fake_github([_rest_comment(n, login, kind, assoc) for n, (login, kind, assoc, _) in enumerate(AUTHORS, 1)])

    got = read(alm).comments

    assert [(c.author, c.source) for c in got] == [(a, s) for a, _, _, s in AUTHORS]
    assert got[0] == Comment("boss", "c1", "2026-12-01T00:00:00Z", "1", "member")


def test_github_reads_all_comment_pages_and_files_them_by_issue():
    alm, calls = _fake_github([_rest_comment(1, "boss", "User", "OWNER", issue=8),
                               {**_rest_comment(2, "boss", "User", "OWNER"), "body": "line\u2028break"}])

    first, second = alm.list()

    assert [c.body for c in first.comments] == ["line\u2028break"] and [c.body for c in second.comments] == ["c1"]
    assert calls[-1][:3] == ["api", "--paginate",
                             "repos/o/r/issues/comments?per_page=100&since=2026-11-01T00:00:00Z"]
    alm.get("7")
    assert calls[-1][:3] == ["api", "--paginate", "repos/o/r/issues/7/comments?per_page=100"]


@pytest.mark.parametrize(("login", "account_type", "association", "source"), AUTHORS)
def test_github_issue_author_source(login, account_type, association, source):
    alm, calls = _fake_github([], {"user": {"login": login, "type": account_type}, "author_association": association})

    assert alm.author_source("#7") == source
    assert calls == [["api", "repos/o/r/issues/7"]]


@pytest.mark.parametrize(("agent_login", "user", "association", "source"), [
    ("acme-agent", {"login": "acme-agent", "type": "User"}, "COLLABORATOR", "agent"),
    ("", {"login": "claude[bot]", "type": "Bot"}, "NONE", "outsider"),
    ("", None, "NONE", "outsider"),
], ids=["machine user", "bot while unset", "deleted account while unset"])
def test_github_agent_is_whoever_agent_login_names(agent_login, user, association, source):
    alm, _ = _fake_github([], {"user": user, "author_association": association}, agent_login)

    assert alm.author_source("7") == source


def test_classify_comment_repeats_no_marker_written_in_the_issue():
    planted = markers.marker("usage", model="forged")
    body = (f"## Acceptance criteria\n- returns 200 {planted}\n- better {planted}\n\n"
            f"## Prerequisites\n- set the token {planted}\n")

    comment = classify(body, "S3", []).to_markdown()

    assert markers.KIND.findall(comment) == ["classify"]


def test_ci_retries_stay_capped_when_agent_login_names_the_workflow(cfg):
    retries = [{**_rest_comment(n, "github-actions[bot]", "Bot", "NONE"), "body": markers.marker("ci-retry", run=str(n))}
               for n in (1, 2)]
    issue = {"number": 7, "title": "T", "state": "OPEN", "labels": [{"name": cfg.labels["review"]}]}
    calls = []

    def runner(args, stdin=None):
        calls.append(args)
        if args[:2] == ["issue", "view"]:
            return json.dumps(issue)
        if "--paginate" in args:
            return "".join(json.dumps(c) + "\n" for c in retries)
        if args[:2] == ["issue", "create"]:
            return "https://github.com/o/r/issues/8\n"
        return "[]" if args[:2] == ["issue", "list"] else ""

    alm = GitHubALM("o/r", runner=runner, agent_login="github-actions[bot]")

    assert not workflow.retry_after_ci_failure(alm, cfg.labels, "7", "u", "9", 2)
    assert not [c for c in calls if c[:2] == ["workflow", "run"]]


def test_classify_comment_leaves_the_rest_of_the_issue_text_as_written():
    written = "shows `[dispatch] auto_risk` for #12, @someone, <new> and C:\\tmp"

    comment = classify(f"## Acceptance criteria\n- {written}\n", "S3", []).to_markdown()

    assert written in comment and "\u200b" not in comment
