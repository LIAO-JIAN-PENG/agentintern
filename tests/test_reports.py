import copy
import json

import pytest

from agentintern import reports


def test_examples_are_valid():
    assert reports.validate(copy.deepcopy(reports.BLOCKED_EXAMPLE))["category"] == "verification"
    assert reports.verdict(reports.validate(copy.deepcopy(reports.VERIFY_EXAMPLE))) == "ready"


def test_blocked_category_must_be_one_of_six():
    bad = {**reports.BLOCKED_EXAMPLE, "category": "other"}
    with pytest.raises(reports.ReportError) as e:
        reports.validate(bad)
    assert any("unknown premise" in p for p in e.value.problems)


def test_blocked_accepts_zh_tw_alias():
    d = reports.validate({**reports.BLOCKED_EXAMPLE, "category": "權限"})
    assert d["category"] == "permission"


def test_just_saying_cannot_do_is_rejected():
    with pytest.raises(reports.ReportError) as e:
        reports.validate({"kind": "blocked", "task": "#1", "stuck_at": "cannot do it"})
    assert len(e.value.problems) >= 3


def test_passed_criterion_requires_evidence():
    d = copy.deepcopy(reports.VERIFY_EXAMPLE)
    d["criteria"][0]["evidence"] = []
    with pytest.raises(reports.ReportError, match="evidence"):
        reports.validate(d)


def test_failed_criterion_requires_note_and_verdict():
    d = copy.deepcopy(reports.VERIFY_EXAMPLE)
    d["criteria"][1] = {"text": "x", "status": "fail"}
    with pytest.raises(reports.ReportError, match="note"):
        reports.validate(d)
    d["criteria"][1]["note"] = "500 error page"
    assert reports.verdict(reports.validate(d)) == "needs-work"


def test_render_contains_machine_marker(tmp_path):
    f = tmp_path / "b.json"
    f.write_text(json.dumps(reports.BLOCKED_EXAMPLE, ensure_ascii=False))
    md = reports.render(reports.load(f))
    assert "<!-- agentintern:blocked category=verification -->" in md
    assert "BLOCKED" in md


def test_cli_extract_from_pr_body(tmp_path, monkeypatch, capsys):
    import io

    from agentintern.cli import main
    body = "Summary\n\n```json verify-report\n" + json.dumps(reports.VERIFY_EXAMPLE, ensure_ascii=False) + "\n```\n"
    monkeypatch.setattr("sys.stdin", io.StringIO(body))
    assert main(["-C", str(tmp_path), "report", "extract", str(tmp_path / "r.json")]) == 0
    assert "ready" in capsys.readouterr().out
    monkeypatch.setattr("sys.stdin", io.StringIO("no report"))
    assert main(["-C", str(tmp_path), "report", "extract", str(tmp_path / "r.json")]) == 1
