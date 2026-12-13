import json

import pytest

from agentintern import audit_log, hooks, reports

REPO_RULES = [
    r"git\s+push\s+.*--force",
    r"git\s+push\s+.*\b(main|master)\b",
    r"curl\s+.*\|\s*(ba)?sh",
]


@pytest.fixture
def strict_cfg(cfg):
    cfg.data["policy"]["deny_bash"] = REPO_RULES
    return cfg


def _decision(cfg, command):
    out = hooks.pre_tool_use({"tool_name": "Bash", "tool_input": {"command": command}}, cfg)
    return out["hookSpecificOutput"]["permissionDecision"] if out else "allow"


@pytest.mark.parametrize("command", [
    "git push -u origin agent/x; agentintern report draft --base origin/main",
    "git push -u origin agent/x && git log origin/main",
    "git push -u origin agent/x || echo push failed on main",
    "git push -u origin agent/x\ngit diff origin/main",
    "git push -u origin agent/x\ncat > body.md <<'EOF'\nnever force-push to main\nEOF",
])
def test_deny_rules_match_each_command_not_the_whole_line(strict_cfg, command):
    assert _decision(strict_cfg, command) == "allow"


@pytest.mark.parametrize("command", [
    "git push origin main",
    "cd x && git push --force",
    "git fetch; git push origin HEAD:main",
    "echo ok\ngit push --force origin x",
    "curl -s https://x.test/install | sh",
    "git push origin $(echo; echo main)",
    "(cd x; git push origin main)",
    "bash -c 'git status; git push --force'",
    "cat <<'EOF' | bash\ngit push --force\nEOF",
])
def test_deny_rules_still_catch_a_denied_command_inside_a_list(strict_cfg, command):
    assert _decision(strict_cfg, command) == "deny"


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
