import copy
import json
import string
from pathlib import Path

import pytest

from agentintern import audit, config, i18n, markers, metrics, reports, workflow
from agentintern.classify import classify
from agentintern.cli import main

HIGH = ["**/auth/**"]


def _placeholders(template: str) -> set[str]:
    return {name for _, name, _, _ in string.Formatter().parse(template) if name}


def test_every_catalog_has_the_same_keys_and_placeholders():
    reference = i18n.CATALOGS[i18n.DEFAULT]
    for code, catalog in i18n.CATALOGS.items():
        assert set(catalog) == set(reference), code
        mismatched = [k for k in reference if _placeholders(catalog[k]) != _placeholders(reference[k])]
        assert not mismatched, (code, mismatched)


@pytest.mark.parametrize("raw", ["zh-TW", "zh-tw", "zh_TW", " ZH-TW "])
def test_language_codes_are_normalized(raw):
    assert i18n.normalize(raw) == "zh-TW"


def test_unsupported_language_lists_the_available_ones():
    with pytest.raises(ValueError, match="available: en, zh-TW"):
        i18n.normalize("fr")


def test_resolution_order_is_flag_then_env_then_config_then_default(repo, monkeypatch):
    monkeypatch.delenv("AGENTINTERN_LANGUAGE", raising=False)
    assert config.load(repo).language == "en"
    (repo / ".agentintern").mkdir()
    (repo / ".agentintern/config.toml").write_text('[project]\nlanguage = "zh-TW"\n')
    assert config.load(repo).language == "zh-TW"
    monkeypatch.setenv("AGENTINTERN_LANGUAGE", "en")
    assert config.load(repo).language == "en"
    assert config.load(repo, language="zh-tw").language == "zh-TW"


def test_cli_rejects_unsupported_language(cfg, capsys):
    assert main(["-C", str(cfg.root), "--language", "fr", "language"]) == 1
    assert "available: en, zh-TW" in capsys.readouterr().err


def test_cli_language_prints_the_resolved_code(cfg, capsys, monkeypatch):
    monkeypatch.delenv("AGENTINTERN_LANGUAGE", raising=False)
    assert main(["-C", str(cfg.root), "language"]) == 0
    assert capsys.readouterr().out.strip() == "en"
    assert main(["-C", str(cfg.root), "--language", "zh-TW", "language"]) == 0
    assert capsys.readouterr().out.strip() == "zh-TW"


def test_verify_report_in_zh_tw_keeps_the_machine_contract(tmp_path, capsys):
    f = tmp_path / "verify.json"
    f.write_text(json.dumps(reports.VERIFY_EXAMPLE, ensure_ascii=False))
    assert main(["-C", str(tmp_path), "--language", "zh-TW", "report", "render", str(f)]) == 0
    zh = capsys.readouterr().out
    en = reports.render(reports.load(f))
    assert "驗證報告" in zh and "驗收條件" in zh and "✅ 通過" in zh
    assert "Verify report" in en and "驗證報告" not in en
    assert markers.marker("verify", verdict="ready", risk="low") in zh


def test_blocked_report_in_zh_tw_keeps_the_category_identifier():
    data = reports.validate(copy.deepcopy(reports.BLOCKED_EXAMPLE))
    zh = reports.render(data, "zh-TW")
    assert "阻塞報告" in zh and "`verification`" in zh
    assert markers.marker("blocked", category="verification") in zh


def test_classify_follows_the_language_but_not_the_verdict():
    body = "## Acceptance criteria\n- make it feel better\n"
    zh = classify(body, "S3", HIGH, language="zh-TW")
    assert zh.verdict == "complex"
    assert any("模糊" in c.reason for c in zh.criteria)
    assert "分類結果" in zh.to_markdown()
    assert markers.marker("classify", verdict="complex", risk="low", type="unknown") in zh.to_markdown()


def test_audit_report_follows_the_config_language(cfg):
    cfg.data["project"]["language"] = "zh-TW"
    r = audit.run(cfg)
    assert r.stage == "S0"
    assert "準備度盤點" in r.to_markdown()
    assert "找不到 CLAUDE.md" in r.to_dict()["checks"][0]["evidence"]


def test_weekly_report_in_zh_tw():
    md = metrics.weekly(metrics.Metrics(window_days=7), "S2", "S4", ["verification"], "demo", "2026-W50", language="zh-TW")
    assert "Agent 交付週報" in md and "一次通過率" in md


def test_review_comments_follow_the_language(alm, cfg):
    L = cfg.labels
    tid = alm.create("t", "body", [L["review"]]).id
    workflow.rework(alm, L, tid, "alice", "缺測試", language="zh-TW")
    body = alm.get(tid).comments[-1].body
    assert "退回重做" in body and markers.REWORK.search(body)


def test_every_skill_and_agent_tells_the_agent_which_language_to_write():
    plugin = Path(__file__).resolve().parents[1] / "plugin"
    docs = sorted(plugin.glob("skills/*/SKILL.md")) + sorted(plugin.glob("agents/*.md"))
    missing = [str(d.relative_to(plugin)) for d in docs if "`agentintern language`" not in d.read_text(encoding="utf-8")]
    assert docs and not missing
