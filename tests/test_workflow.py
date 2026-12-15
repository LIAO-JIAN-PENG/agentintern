import json

import pytest

from agentintern import markers, reports, workflow
from agentintern.alm import PROVIDERS, LocalALM, get_alm


def _task(alm, labels=()):
    return alm.create("t", "body", list(labels)).id


def test_marker_format_round_trips_through_parsers():
    text = markers.marker("blocked", category="verification")
    assert text == "<!-- agentintern:blocked category=verification -->"
    assert markers.BLOCKED.search(text).group(1) == "verification"
    assert markers.AGENT_REPORT.search(text) and markers.has_any(text)


def test_post_blocked_report_moves_to_blocked_with_category(alm, cfg):
    L = cfg.labels
    tid = _task(alm, [L["in_progress"]])
    workflow.post_report(alm, L, tid, reports.validate(dict(reports.BLOCKED_EXAMPLE)))
    t = alm.get(tid)
    assert set(t.labels) == {L["blocked"], f"{L['blocked_prefix']}verification"}
    assert markers.BLOCKED.search(t.comments[-1].body)


def test_post_verify_report_moves_to_review(alm, cfg):
    L = cfg.labels
    tid = _task(alm, [L["in_progress"]])
    workflow.post_report(alm, L, tid, reports.validate(dict(reports.VERIFY_EXAMPLE)))
    assert alm.get(tid).labels == [L["review"]]


def test_post_verify_report_after_rework_removes_rejected(alm, cfg):
    L = cfg.labels
    tid = _task(alm, [L["review"]])
    workflow.rework(alm, L, tid, "alice", "missing test")
    alm.add_labels(tid, [L["in_progress"]])
    workflow.post_report(alm, L, tid, reports.validate(dict(reports.VERIFY_EXAMPLE)))
    assert L["rejected"] not in alm.get(tid).labels


def test_accept_and_rework_transitions(alm, cfg):
    L = cfg.labels
    tid = _task(alm, [L["review"]])
    workflow.rework(alm, L, tid, "alice", "missing test")
    assert set(alm.get(tid).labels) == {L["rejected"], L["ready"]}
    assert markers.REWORK.search(alm.get(tid).comments[-1].body)
    workflow.accept(alm, L, tid, "alice")
    assert L["accepted"] in alm.get(tid).labels and L["rejected"] not in alm.get(tid).labels


def test_accept_clears_hold(alm, cfg):
    L = cfg.labels
    tid = _task(alm, [L["review"], L["hold"]])
    workflow.accept(alm, L, tid, "alice")
    assert alm.get(tid).labels == [L["accepted"]]


def test_rework_requires_reason(alm, cfg):
    with pytest.raises(ValueError):
        workflow.rework(alm, cfg.labels, _task(alm), "alice", "")


def test_label_colors_cover_states_and_every_blocked_category(cfg):
    colors = workflow.label_colors(cfg.labels)
    assert set(cfg.labels[k] for k in workflow.LABEL_COLORS) <= set(colors)
    assert sum(k.startswith(cfg.labels["blocked_prefix"]) for k in colors) == 6


def test_alm_registry_resolves_configured_provider(cfg):
    assert isinstance(get_alm(cfg), LocalALM)
    assert {"github", "local"} <= set(PROVIDERS)
    cfg["alm"]["provider"] = "nope"
    with pytest.raises(ValueError, match="available: github, local"):
        get_alm(cfg)


def test_extract_report_from_pr_body():
    assert reports.extract_from_pr("```json verify-report\n{}\n```") == "{}"
    assert reports.extract_from_pr("nothing") is None


def test_fail_environment_blocks_a_task_that_never_reported(alm, cfg):
    L = cfg.labels
    tid = _task(alm, [L["in_progress"]])
    assert workflow.fail_environment(alm, L, tid, "https://example.test/run/1")
    t = alm.get(tid)
    assert set(t.labels) == {L["blocked"], f"{L['blocked_prefix']}environment"}
    assert "https://example.test/run/1" in t.comments[-1].body
    assert markers.BLOCKED.search(t.comments[-1].body).group(1) == "environment"


def test_fail_environment_keeps_labels_after_a_report(alm, cfg):
    L = cfg.labels
    tid = _task(alm, [L["in_progress"]])
    workflow.post_report(alm, L, tid, reports.validate(dict(reports.VERIFY_EXAMPLE)))
    before = (set(alm.get(tid).labels), len(alm.get(tid).comments))
    assert not workflow.fail_environment(alm, L, tid, "https://example.test/run/1")
    assert (set(alm.get(tid).labels), len(alm.get(tid).comments)) == before


def test_accept_clears_blocked_labels(alm, cfg):
    L = cfg.labels
    tid = _task(alm, [L["blocked"], f"{L['blocked_prefix']}environment"])
    workflow.accept(alm, L, tid, "me")
    assert set(alm.get(tid).labels) == {L["accepted"]}


USAGE_OUTPUT = ('{"model": "claude-sonnet-5-5", "usage": {"input_tokens": 120, "output_tokens": 45}, '
                '"total_cost_usd": 0.5, "duration_ms": 12300}')


def test_post_usage_comment_marker_round_trips(alm):
    from agentintern import evals
    tid = _task(alm)
    workflow.post_usage(alm, tid, evals.parse_usage(USAGE_OUTPUT))
    body = alm.get(tid).comments[-1].body
    assert markers.parse_usage(body) == {"model": "claude-sonnet-5-5", "input_tokens": "120",
                                         "output_tokens": "45", "cost_usd": "0.5", "duration_s": "12.3"}


def test_post_usage_missing_fields_are_empty(alm):
    from agentintern import evals
    tid = _task(alm)
    workflow.post_usage(alm, tid, evals.parse_usage('{"num_turns": 3}'))
    assert markers.parse_usage(alm.get(tid).comments[-1].body) == {
        "model": "", "input_tokens": "", "output_tokens": "", "cost_usd": "", "duration_s": ""}


REAL_RESULT = {
    "type": "result", "total_cost_usd": 1.29, "duration_ms": 60000,
    "usage": {"input_tokens": 46, "cache_creation_input_tokens": 75741,
              "cache_read_input_tokens": 1798469, "output_tokens": 900},
    "modelUsage": {"claude-haiku-5-5": {"costUSD": 0.0003}, "claude-opus-5-5": {"costUSD": 1.29}}}


def test_parse_usage_picks_costliest_model_and_sums_cache_input():
    from agentintern import evals
    usage = evals.parse_usage(json.dumps(REAL_RESULT))
    assert usage["model"] == "claude-opus-5-5"
    assert usage["input_tokens"] == 46 + 75741 + 1798469
    assert usage["output_tokens"] == 900


def test_parse_usage_reads_last_result_of_message_array():
    from agentintern import evals
    messages = [{"type": "system"}, {"type": "result", "total_cost_usd": 9.0},
                {"type": "assistant"}, REAL_RESULT, {"type": "system"}]
    usage = evals.parse_usage(json.dumps(messages))
    assert usage["model"] == "claude-opus-5-5"
    assert usage["cost_usd"] == 1.29
    assert usage["duration_s"] == 60.0


def test_report_usage_cli_rejects_bad_input(tmp_path, monkeypatch, capsys):
    from agentintern.cli import main
    bad = tmp_path / "bad.json"
    bad.write_text("not json")
    assert main(["-C", str(tmp_path), "report", "usage", "1", "--from", str(bad)]) == 1
    assert main(["-C", str(tmp_path), "report", "usage", "1", "--from", str(tmp_path / "none.json")]) == 1
    assert "✖" in capsys.readouterr().err


def _review_task(alm, cfg):
    t = alm.create("t", "")
    alm.add_labels(t.id, [cfg.labels["review"]])
    return t.id


def test_ci_failure_puts_task_back_in_progress_and_restarts_agent(cfg, alm):
    tid = _review_task(alm, cfg)
    assert workflow.retry_after_ci_failure(alm, cfg.labels, tid, "https://ci/9", "9", 2)
    labels = alm.get(tid).labels
    assert cfg.labels["in_progress"] in labels and cfg.labels["review"] not in labels
    assert alm.triggered_ci_runs == {tid: "9"}
    assert "agentintern:ci-retry" in alm.get(tid).comments[-1].body


def test_ci_retries_stop_at_the_limit_and_block_the_task(cfg, alm):
    tid = _review_task(alm, cfg)
    for run in ("1", "2"):
        assert workflow.retry_after_ci_failure(alm, cfg.labels, tid, "u", run, 2)
        alm.remove_labels(tid, [cfg.labels["in_progress"]])
        alm.add_labels(tid, [cfg.labels["review"]])
    assert not workflow.retry_after_ci_failure(alm, cfg.labels, tid, "u", "3", 2)
    labels = alm.get(tid).labels
    assert cfg.labels["blocked"] in labels and f"{cfg.labels['blocked_prefix']}verification" in labels
    assert alm.triggered == [tid, tid]


def test_ci_failure_ignores_tasks_not_in_review(cfg, alm):
    tid = alm.create("t", "").id
    assert not workflow.retry_after_ci_failure(alm, cfg.labels, tid, "u", "1", 2)
    assert alm.triggered == []
