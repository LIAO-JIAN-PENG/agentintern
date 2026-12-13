import json
from pathlib import Path

from agentintern import audit, config, scaffold
from agentintern.cli import main

ROOT = Path(__file__).resolve().parents[1]


def test_empty_repo_is_s0(cfg):
    r = audit.run(cfg)
    assert r.stage == "S0"
    assert "knowledge" in r.weakest


def test_s1_needs_architecture_section(cfg):
    (cfg.root / "CLAUDE.md").write_text("# x\n\n## Architecture\n\nlayering\n")
    assert audit.run(cfg).stage == "S1"


def test_s2_requirements(cfg):
    root = cfg.root
    (root / "CLAUDE.md").write_text("# x\n## Architecture\n- a\n## Build\n`pip install -e .`\n## Test\n`pytest`\n")
    (root / "scripts").mkdir()
    (root / "scripts/dev-up.sh").write_text("#!/bin/sh\n")
    (root / ".worktreeinclude").write_text(".env\n")
    (root / "tests").mkdir()
    (root / "tests/test_x.py").write_text("")
    (root / ".claude").mkdir()
    (root / ".claude/settings.json").write_text(json.dumps({"permissions": {"allow": ["Bash(pytest*)"]}}))
    r = audit.run(cfg)
    assert r.stage == "S2"
    assert "verification" in r.weakest


def test_warn_blocks_stage_only_when_asked(cfg):
    (cfg.root / "CLAUDE.md").write_text("# project\njust one line\n")
    assert audit.run(cfg).stage == "S1"
    assert audit.run(cfg, warn_blocks_stage=True).stage == "S0"


def test_init_scaffold_does_not_overwrite_and_reaches_s1(repo):
    written = scaffold.init(repo)
    assert "CLAUDE.md" in written and ".gitignore" in written
    assert scaffold.init(repo) == []
    assert audit.run(config.load(repo)).stage == "S1"


def test_json_output_has_stage(cfg, capsys):
    assert main(["-C", str(cfg.root), "audit", "--json"]) == 0
    data = json.loads(capsys.readouterr().out)
    assert data["stage"] == "S0" and data["gaps"]


def test_min_stage_gate(cfg):
    assert main(["-C", str(cfg.root), "audit", "--min-stage", "S2"]) == 1


def test_dogfood_this_repo_meets_min_stage():
    cfg = config.load(ROOT)
    r = audit.run(cfg)
    from agentintern.premises import stage_index
    assert stage_index(r.stage) >= stage_index(cfg["project"]["min_stage"]), r.to_markdown()


def _ci_workflow(cfg):
    (cfg.root / ".github/workflows").mkdir(parents=True)
    (cfg.root / ".github/workflows/ci.yml").write_text("on: pull_request\njobs:\n  t:\n    steps:\n      - run: pytest\n")


def _check(r, cid):
    return next(c for c in r.checks if c.id == cid)


def test_evidence_reports_latest_ci_run(cfg):
    _ci_workflow(cfg)
    runs = [{"conclusion": "success", "url": "https://x/runs/9", "status": "completed"}]
    r = audit.run(cfg, evidence=lambda args: json.dumps(runs))
    c = _check(r, "verify.ci")
    assert c.status == audit.PASS
    assert "success" in c.evidence and "https://x/runs/9" in c.evidence


def test_evidence_warns_when_last_five_ci_runs_failed(cfg):
    _ci_workflow(cfg)
    runs = [{"conclusion": "failure", "url": f"https://x/runs/{i}", "status": "completed"} for i in range(5)]
    r = audit.run(cfg, evidence=lambda args: json.dumps(runs))
    assert _check(r, "verify.ci").status == audit.WARN


def test_evidence_survives_gh_failure(cfg):
    _ci_workflow(cfg)

    def broken(args):
        raise RuntimeError("no gh")

    c = _check(audit.run(cfg, evidence=broken), "verify.ci")
    assert c.status == audit.PASS and "no gh" in c.evidence


def test_without_evidence_output_is_unchanged(cfg):
    _ci_workflow(cfg)
    assert "latest ci run" not in _check(audit.run(cfg), "verify.ci").evidence


def test_every_check_has_a_hint(cfg):
    from agentintern import i18n
    for lang in i18n.CATALOGS:
        for cid, *_ in audit.CHECKS:
            assert i18n.t(lang, f"check.{cid}.hint").strip()


def test_gap_list_uses_per_check_hint(cfg):
    md = audit.run(cfg).to_markdown()
    row = next(line for line in md.splitlines() if "regression eval set" in line and "→" in line)
    assert "evals/" in row


def test_json_checks_have_hint(cfg, capsys):
    data = audit.run(cfg).to_dict()
    assert all(c["hint"] for c in data["checks"])
