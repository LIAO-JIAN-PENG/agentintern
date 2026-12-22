import json
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from agentintern import cli, metrics, scaffold
from agentintern.alm import Comment, GitHubALM, LocalALM, Task
from agentintern.markers import marker

NOW = datetime(2026, 6, 30, tzinfo=UTC)


def stamp(days_ago: float) -> str:
    return (NOW - timedelta(days=days_ago)).strftime("%Y-%m-%dT%H:%M:%SZ")


def accepted(tid: str, days_ago: float) -> Task:
    at = stamp(days_ago)
    return Task(tid, "t", labels=["agent:accepted"], state="closed", created_at=at, updated_at=at, closed_at=at,
                comments=[Comment("m", marker("accept"), at, source="member")])


def bug(tid: str, days_ago: float, body: str) -> Task:
    at = stamp(days_ago)
    return Task(tid, "bug", body=body, created_at=at, updated_at=at)


def by_member(task_id: str) -> str:
    return "member"


def observe(cfg, tasks, reverts=None, days=7):
    m = metrics.compute(tasks, cfg, days=days, now=NOW, author_source=by_member,
                        reverts=None if reverts is None else lambda since: reverts)
    return m.defective, m.observed


@pytest.mark.parametrize("body", [
    "Caused by: #1",
    "Crash on start.\r\n\r\ncaused by: #1\r\n",
    "### Goal\n\nfix\n\n### Caused by\n\n#1\n\n### Scope\n\n_No response_",
    "### Caused by\r\n\r\n1\r\n",
    "Caused by: #7, #1",
])
def test_a_bug_naming_the_task_within_14_days_makes_it_defective(cfg, body):
    assert observe(cfg, [accepted("1", 30), bug("2", 20, body)]) == (1, 1)


@pytest.mark.parametrize("body", [
    "This was caused by: #1",
    "Caused by: #<n>",
    "### Caused by\n\n_No response_\n\n### Scope\n\n#1",
    "Caused by: #11",
    "Related to #1",
])
def test_other_mentions_of_a_task_are_not_defects(cfg, body):
    assert observe(cfg, [accepted("1", 30), bug("2", 20, body)]) == (0, 1)


@pytest.mark.parametrize(("opened_days_ago", "defective"), [(31, 0), (30, 1), (16, 1), (15.9, 0)])
def test_only_bugs_opened_in_the_14_days_after_acceptance_count(cfg, opened_days_ago, defective):
    assert observe(cfg, [accepted("1", 30), bug("2", opened_days_ago, "Caused by: #1")]) == (defective, 1)


@pytest.mark.parametrize(("reverted_days_ago", "defective"), [(31, 0), (29, 1), (16, 1), (15, 0)])
def test_only_reverts_in_the_14_days_after_acceptance_count(cfg, reverted_days_ago, defective):
    assert observe(cfg, [accepted("1", 30)], {"1": [stamp(reverted_days_ago)]}) == (defective, 1)


def test_tasks_still_under_observation_are_in_neither_count(cfg):
    tasks = [accepted("1", 13.9), accepted("2", 14), bug("3", 5, "Caused by: #1")]
    assert observe(cfg, tasks, {"1": [stamp(5)]}) == (0, 1)


def test_a_task_with_a_bug_and_a_revert_is_counted_once(cfg):
    tasks = [accepted("1", 30), bug("2", 20, "Caused by: #1"), bug("3", 19, "Caused by: #1")]
    assert observe(cfg, tasks, {"1": [stamp(18)]}) == (1, 1)


def test_the_observed_cohort_is_not_limited_to_the_report_window(cfg):
    assert observe(cfg, [accepted("1", 200), accepted("2", 40)], days=1) == (0, 2)


def test_the_first_acceptance_starts_the_observation(cfg):
    task = accepted("1", 30)
    task.comments.append(Comment("m", marker("accept"), stamp(1), source="member"))
    assert observe(cfg, [task, bug("2", 20, "Caused by: #1")]) == (1, 1)


def test_a_labelled_task_without_an_accept_marker_is_observed_from_its_close(cfg):
    task = accepted("1", 30)
    task.comments = []
    assert observe(cfg, [task, bug("2", 20, "Caused by: #1")]) == (1, 1)


def test_reverts_are_looked_up_once_since_the_oldest_observed_acceptance(cfg):
    asked = []

    def reverts(since):
        asked.append(since)
        return {}

    metrics.compute([accepted("1", 20), accepted("2", 40), accepted("3", 2)], cfg, now=NOW, reverts=reverts)
    metrics.compute([accepted("3", 2)], cfg, now=NOW, reverts=reverts)
    assert asked == [stamp(40)]


@pytest.mark.parametrize(("language", "line"), [
    ("en", "After accept  1 of 2 accepted tasks had a defect "
           "(observed for 14 days; across the 3 issues read, not only this period)\n"),
    ("zh-TW", "驗收後出問題  1 / 2（已滿 14 天觀察期的 accepted 任務；範圍：讀到的 3 個 issue，不限本期）\n"),
])
def test_weekly_lists_defective_and_observed_tasks(cfg, language, line):
    tasks = [accepted("1", 30), accepted("2", 30), bug("3", 20, "Caused by: #1")]
    m = metrics.compute(tasks, cfg, now=NOW, author_source=by_member)
    assert line in metrics.weekly(m, "S2", "S3", [], "demo", language=language)


@pytest.mark.parametrize(("language", "line"), [("en", "After accept  —\n"), ("zh-TW", "驗收後出問題  —\n")])
def test_weekly_shows_a_dash_when_no_task_has_been_observed_long_enough(cfg, language, line):
    m = metrics.compute([accepted("1", 3)], cfg, now=NOW)
    assert line in metrics.weekly(m, "S2", "S3", [], "demo", language=language)


def test_metrics_json_counts_bugs_and_reverts_from_the_local_alm(cfg, capsys, monkeypatch):
    alm = LocalALM(cfg.root / ".agentintern/local-alm.json")
    old = (datetime.now(UTC) - timedelta(days=20)).strftime("%Y-%m-%dT%H:%M:%SZ")
    soon = (datetime.now(UTC) - timedelta(days=19)).strftime("%Y-%m-%dT%H:%M:%SZ")
    for title in ("reverted", "buggy", "clean"):
        t = alm.create(title, "", ["agent:accepted"])
        alm.comment(t.id, marker("accept"))
    data = json.loads(alm.path.read_text())
    for task in data.values():
        task["comments"][0]["created_at"] = old
    data["4"] = {"id": "4", "title": "bug", "body": "Caused by: #2", "created_at": soon}
    alm.path.write_text(json.dumps(data))
    alm.mark_reverted("1", soon)

    monkeypatch.chdir(cfg.root)
    assert cli.main(["metrics", "--json"]) == 0
    got = json.loads(capsys.readouterr().out)
    assert (got["defective"], got["observed"]) == (2, 3)


def github(prs, commits=(), default_branch="main"):
    calls = []

    def run(args, stdin=None):
        calls.append(args)
        if args[:2] == ["pr", "list"]:
            return json.dumps(prs)
        if args[1] == "repos/o/r":
            return f"{default_branch}\n"
        return "".join(json.dumps([at, message]) + "\n" for at, message in commits)

    return GitHubALM("o/r", runner=run), calls


def pr(number, sha, closes=(), branch="", body="", merged_at="2026-06-01T00:00:00Z"):
    return {"number": number, "url": f"https://github.com/o/r/pull/{number}", "headRefName": branch or f"b{number}",
            "body": body, "mergedAt": merged_at, "mergeCommit": {"oid": sha},
            "closingIssuesReferences": [{"number": n} for n in closes]}


def test_github_revert_button_pull_requests_revert_the_tasks_of_the_original():
    alm, calls = github([
        pr(10, "a" * 40, closes=[1, 2]),
        pr(11, "b" * 40, branch="agent/3-slug"),
        pr(20, "c" * 40, body="Reverts o/r#10", merged_at="2026-06-03T00:00:00Z"),
        pr(21, "d" * 40, body="Reverts o/r#11\r\n", merged_at="2026-06-04T00:00:00Z"),
    ])
    assert alm.reverts("2026-06-01T00:00:00Z") == {
        "1": ["2026-06-03T00:00:00Z"], "2": ["2026-06-03T00:00:00Z"], "3": ["2026-06-04T00:00:00Z"]}


def test_github_revert_lookup_reads_the_default_branch_of_the_repo():
    alm, calls = github([], default_branch="master")
    alm.reverts("2026-06-01T00:00:00Z")
    listed = next(c for c in calls if c[:2] == ["pr", "list"])
    assert listed[listed.index("--base") + 1] == "master"
    log = next(c for c in calls if "--paginate" in c)
    assert "repos/o/r/commits?since=2026-06-01T00:00:00Z&per_page=100" in log


def test_git_revert_of_a_merge_commit_reverts_its_task():
    sha = "0123456789abcdef0123456789abcdef01234567"
    alm, _ = github([pr(10, sha, closes=[1])], [
        ("2026-06-05T00:00:00Z", f'Revert "Merge"\n\nThis reverts commit {sha}, reversing\nchanges made to abc.'),
        ("2026-06-06T00:00:00Z", f"This reverts commit {sha[:10]}."),
        ("2026-06-07T00:00:00Z", f"This reverts commit {'f' * 40}."),
    ])
    assert alm.reverts("2026-06-01T00:00:00Z") == {"1": ["2026-06-05T00:00:00Z", "2026-06-06T00:00:00Z"]}


@pytest.mark.parametrize("body", ["Reverts other/repo#10", "This reverts nothing, see #10", "Reverts o/r#99", ""])
def test_unrelated_pull_request_bodies_revert_nothing(body):
    alm, _ = github([pr(10, "a" * 40, closes=[1]), pr(20, "c" * 40, body=body)])
    assert alm.reverts("2026-06-01T00:00:00Z") == {}


@pytest.mark.parametrize("template", [
    (Path(__file__).parents[1] / ".github/ISSUE_TEMPLATE/agent-task.yml").read_text(encoding="utf-8"),
    scaffold.ISSUE_TEMPLATE,
], ids=["this repo", "agentintern init"])
def test_the_agent_task_templates_have_the_caused_by_field(template):
    assert "label: Caused by\n" in template
