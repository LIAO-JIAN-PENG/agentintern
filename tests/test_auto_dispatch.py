import json

import pytest

from agentintern import autodispatch, config, i18n, markers
from agentintern.alm import GitHubALM
from agentintern.cli import main

GOOD = "## Acceptance criteria\n- 指令輸出 `ok`\n"
HIGH = GOOD + "\n## Scope\n- .github/workflows/x.yml\n"


def _enable(cfg, risks=("low",), limit=2):
    cfg.data["dispatch"] = {"auto_risk": list(risks), "wip_limit": limit}


def _issue(alm, body=GOOD, labels=(), milestone=""):
    t = alm.create("t", body, list(labels))
    if milestone:
        data = alm._load()
        data[t.id].milestone = milestone
        alm._save(data)
    return t.id


def test_config_defaults_and_validation(repo):
    assert config.load(repo)["dispatch"] == {"auto_risk": [], "wip_limit": 2}
    (repo / ".agentintern").mkdir()
    for text, needle in (("auto_risk = ['urgent']", "auto_risk"), ("wip_limit = 0", "wip_limit"),
                         ("wip_limit = 'x'", "wip_limit")):
        (repo / ".agentintern/config.toml").write_text(f"[dispatch]\n{text}\n")
        with pytest.raises(ValueError, match=needle):
            config.load(repo)


def test_off_dispatches_nothing(alm, cfg, capsys):
    _issue(alm)
    assert main(["-C", str(cfg.root), "auto-dispatch"]) == 0
    assert "off" in capsys.readouterr().out
    assert alm.triggered == [] and alm.get("1").labels == []


def test_dispatches_routine_and_marks_wip(alm, cfg):
    _enable(cfg)
    tid = _issue(alm)
    autodispatch.dispatch(alm, cfg, "S2")
    t = alm.get(tid)
    assert cfg.labels["in_progress"] in t.labels
    assert "auto-dispatch risk=low" in t.comments[-1].body and markers.has_any(t.comments[-1].body)
    assert alm.triggered == [tid]


def test_risk_filter_and_non_routine(alm, cfg):
    _enable(cfg)
    high = _issue(alm, HIGH)
    vague = _issue(alm, "no criteria")
    result = autodispatch.plan(alm, cfg, "S3")
    assert result.picks == []
    reasons = {s.task_id: s.reason_key for s in result.skipped}
    assert reasons == {high: "auto_dispatch.skip.risk", vague: "auto_dispatch.skip.not_routine"}


def test_skips_issues_already_in_workflow(alm, cfg):
    _enable(cfg)
    _issue(alm, labels=[cfg.labels["review"]])
    assert autodispatch.plan(alm, cfg, "S2").skipped == []


def test_wip_limit_counts_existing(alm, cfg):
    _enable(cfg, limit=2)
    _issue(alm, labels=[cfg.labels["human"]])
    a, b = _issue(alm), _issue(alm)
    result = autodispatch.plan(alm, cfg, "S2")
    assert [p[0] for p in result.picks] == [a]
    assert result.skipped[0].task_id == b and result.skipped[0].reason_key == "auto_dispatch.skip.wip_full"


def test_order_by_milestone_then_number(alm, cfg):
    _enable(cfg, limit=10)
    none = _issue(alm)
    v2 = _issue(alm, milestone="v0.2")
    v1b = _issue(alm, milestone="v0.1")
    v1a = _issue(alm, milestone="v0.1")
    assert [p[0] for p in autodispatch.plan(alm, cfg, "S2").picks] == [v1b, v1a, v2, none]


def test_dry_run_changes_nothing(alm, cfg, capsys):
    _enable(cfg)
    _issue(alm)
    result = autodispatch.dispatch(alm, cfg, "S2", dry_run=True)
    assert len(result.picks) == 1
    assert alm.get("1").labels == [] and alm.get("1").comments == [] and alm.triggered == []


def test_github_trigger_agent_args_and_milestone():
    calls = []
    alm = GitHubALM(repo="o/r", runner=lambda args, stdin: calls.append(args) or "")
    alm.trigger_agent("#7")
    assert calls == [["workflow", "run", "agent.yml", "-R", "o/r", "-f", "issue=7"]]
    out = json.dumps({"number": 7, "milestone": {"title": "v0.2"}, "labels": []})
    assert GitHubALM(runner=lambda a, s: "" if a[0] == "api" else out).get("7").milestone == "v0.2"
    out = json.dumps({"number": 7, "milestone": None, "labels": []})
    assert GitHubALM(runner=lambda a, s: "" if a[0] == "api" else out).get("7").milestone == ""


def test_hold_skips_only_auto_dispatch(alm, cfg):
    _enable(cfg, limit=1)
    held = _issue(alm, labels=[cfg.labels["hold"]])
    other = _issue(alm)
    result = autodispatch.plan(alm, cfg, "S2")
    assert [p[0] for p in result.picks] == [other]
    assert [(s.task_id, s.reason_key) for s in result.skipped] == [(held, "auto_dispatch.skip.hold")]
    assert autodispatch.dispatch(alm, cfg, "S2", dry_run=True).skipped[0].reason_key == "auto_dispatch.skip.hold"
    assert alm.get(held).labels == [cfg.labels["hold"]]


def test_hold_does_not_block_manual_ready_or_count_as_wip(alm, cfg):
    _enable(cfg, limit=1)
    _issue(alm, labels=[cfg.labels["hold"]])
    _issue(alm, labels=[cfg.labels["hold"], cfg.labels["ready"]])
    assert cfg.labels["hold"] not in autodispatch.WIP_LABELS
    assert alm.get("2").labels.count(cfg.labels["ready"]) == 1
    assert autodispatch.plan(alm, cfg, "S2").picks == []


def test_skips_routine_issue_opened_by_someone_outside_the_repo(alm, cfg):
    _enable(cfg)
    outsider = _issue(alm)
    alm.mark_external(outsider)
    member = _issue(alm)
    autodispatch.dispatch(alm, cfg, "S2")
    assert alm.triggered == [member]
    result = autodispatch.plan(alm, cfg, "S2")
    assert {s.task_id: s.reason_key for s in result.skipped} == {outsider: "auto_dispatch.skip.external_author"}
    assert alm.get(outsider).labels == [] and alm.get(outsider).comments == []


@pytest.mark.parametrize(("association", "member"), [
    ("OWNER", True), ("MEMBER", True), ("COLLABORATOR", True),
    ("CONTRIBUTOR", False), ("NONE", False), ("", False),
])
def test_github_counts_only_owner_member_and_collaborator_as_members(association, member):
    calls = []

    def runner(args, stdin=None):
        calls.append(args)
        return association + "\n"

    assert GitHubALM(runner=runner).opened_by_member("#7") is member
    assert calls == [["api", "repos/{owner}/{repo}/issues/7", "-q", ".author_association"]]


@pytest.mark.parametrize("work", ["pr", "branch"])
def test_skips_issue_with_open_pr_or_branch(alm, cfg, work):
    _enable(cfg, limit=5)
    busy, free = _issue(alm), _issue(alm)
    alm.work[busy] = work
    result = autodispatch.dispatch(alm, cfg, "S2")
    assert [p[0] for p in result.picks] == [free]
    assert [(s.task_id, s.reason_key) for s in result.skipped] == [(busy, f"auto_dispatch.skip.{work}")]
    assert alm.triggered == [free]


def test_dry_run_reports_why_work_in_flight_is_skipped(alm, cfg):
    _enable(cfg)
    pr, branch = _issue(alm), _issue(alm)
    alm.work.update({pr: "pr", branch: "branch"})
    result = autodispatch.dispatch(alm, cfg, "S2", dry_run=True)
    reasons = {s.task_id: i18n.t(cfg.language, s.reason_key) for s in result.skipped}
    assert "PR" in reasons[pr] and "branch" in reasons[branch]
    assert alm.triggered == []


def test_github_open_work_queries():
    def make(prs, refs, ahead="2"):
        calls = []

        def runner(args, stdin=None):
            calls.append(args)
            if "-q" in args and args[-1] == ".ahead_by":
                return ahead
            return prs if args[0] == "pr" else refs

        return GitHubALM(repo="o/r", runner=runner), calls

    pr_json = json.dumps([{"headRefName": "agent/83-x"}, {"headRefName": "agent/9-y"}])
    alm, _ = make(pr_json, "")
    assert alm.open_work("#83") == "pr" and alm.open_work("8") == ""
    alm, calls = make("[]", "refs/heads/agent/5-z\n")
    assert alm.open_work("5") == "branch"
    assert calls[-2][1] == "repos/o/r/git/matching-refs/heads/agent/5-"
    assert calls[-1][1] == "repos/o/r/compare/main...agent/5-z"
    alm, _ = make("[]", "refs/heads/agent/5-z\n", ahead="0\n")
    assert alm.open_work("5") == ""
    alm, _ = make("[]", "")
    assert alm.open_work("5") == ""


def test_filtered_issues_never_query_open_work(alm, cfg):
    _enable(cfg)
    _issue(alm, HIGH)
    _issue(alm, "no criteria")
    _issue(alm, labels=[cfg.labels["hold"]])
    queried = []
    alm.open_work = lambda task_id: queried.append(task_id) or ""
    autodispatch.plan(alm, cfg, "S3")
    assert queried == []


def _failing_trigger(alm, bad):
    def trigger(task_id, ci_run=""):
        if task_id in bad:
            raise RuntimeError("HTTP 422")
        alm.triggered.append(task_id)
    alm.trigger_agent = trigger


def test_failed_trigger_restores_issue_and_continues_with_others(alm, cfg):
    _enable(cfg, limit=2)
    bad, good = _issue(alm), _issue(alm)
    _failing_trigger(alm, {bad})
    result = autodispatch.dispatch(alm, cfg, "S2")
    assert [f.task_id for f in result.failed] == [bad] and "422" in result.failed[0].error
    assert [p[0] for p in result.picks] == [good]
    assert alm.get(bad).labels == []
    assert cfg.labels["in_progress"] in alm.get(good).labels
    assert alm.triggered == [good]


def test_repeated_failures_do_not_fill_wip(alm, cfg):
    _enable(cfg, limit=2)
    ids = [_issue(alm) for _ in range(3)]
    _failing_trigger(alm, set(ids))
    for _ in range(3):
        result = autodispatch.dispatch(alm, cfg, "S2")
        assert len(result.failed) == 2 and result.picks == []
    assert all(alm.get(i).labels == [] for i in ids)


def test_cli_reports_which_issue_failed_and_why(alm, cfg, capsys, monkeypatch):
    (cfg.root / ".agentintern/config.toml").write_text(
        '[alm]\nprovider = "local"\nagent_login = "bot"\n[dispatch]\nauto_risk = ["low"]\n')
    bad = _issue(alm)
    _failing_trigger(alm, {bad})
    monkeypatch.setattr("agentintern.cli.auto_dispatch.get_alm", lambda _cfg: alm)
    monkeypatch.setattr("agentintern.cli.auto_dispatch.repo_stage", lambda *_: "S2")
    assert main(["-C", str(cfg.root), "auto-dispatch"]) == 0
    out = capsys.readouterr().out
    assert f"#{bad}" in out and "422" in out
