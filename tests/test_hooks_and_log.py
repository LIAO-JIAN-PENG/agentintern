import json

from agentintern import audit_log, hooks, reports


def test_pre_tool_use_denies_force_push(cfg):
    out = hooks.pre_tool_use({"tool_name": "Bash", "tool_input": {"command": "git push --force origin x"}}, cfg)
    assert out["hookSpecificOutput"]["permissionDecision"] == "deny"
    ok, n, _ = audit_log.verify(cfg.path("audit_log"))
    assert ok and n == 1


def test_pre_tool_use_allows_and_logs(cfg):
    assert hooks.pre_tool_use({"tool_name": "Read", "tool_input": {"file_path": "a.py"}}, cfg) is None
    line = json.loads(cfg.path("audit_log").read_text().splitlines()[-1])
    assert line["decision"] == "allow" and line["input"] == {"file_path": "a.py"}


def test_audit_log_detects_tampering(tmp_path):
    p = tmp_path / "a.jsonl"
    for i in range(3):
        audit_log.append(p, {"i": i})
    assert audit_log.verify(p)[0]
    lines = p.read_text().splitlines()
    rec = json.loads(lines[1])
    rec["i"] = 99
    lines[1] = json.dumps(rec)
    p.write_text("\n".join(lines) + "\n")
    ok, n, err = audit_log.verify(p)
    assert not ok and n == 1 and "modified" in err


def test_audit_log_detects_deletion(tmp_path):
    p = tmp_path / "a.jsonl"
    for i in range(3):
        audit_log.append(p, {"i": i})
    lines = p.read_text().splitlines()
    p.write_text("\n".join([lines[0], lines[2]]) + "\n")
    assert not audit_log.verify(p)[0]


def test_stop_noop_in_local_mode(cfg, monkeypatch):
    monkeypatch.delenv("AGENTINTERN_REQUIRE_REPORT", raising=False)
    assert hooks.stop({}, cfg) is None


def test_stop_blocks_once_without_report(cfg, monkeypatch):
    monkeypatch.setenv("AGENTINTERN_REQUIRE_REPORT", "1")
    out = hooks.stop({}, cfg)
    assert out["decision"] == "block" and "blocked report" in out["reason"]
    assert hooks.stop({"stop_hook_active": True}, cfg) is None


def test_stop_reports_problems_then_passes(cfg, monkeypatch):
    monkeypatch.setenv("AGENTINTERN_REQUIRE_REPORT", "1")
    d = cfg.path("reports_dir")
    d.mkdir(parents=True)
    (d / "blocked.json").write_text(json.dumps({"kind": "blocked", "task": "#1"}))
    out = hooks.stop({}, cfg)
    assert "category" in out["reason"]
    (d / "blocked.json").write_text(json.dumps(reports.BLOCKED_EXAMPLE, ensure_ascii=False))
    assert hooks.stop({}, cfg) is None
