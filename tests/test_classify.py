import pytest

from agentintern import config, scaffold
from agentintern.classify import NO_CRITERIA, classify, match_risk

HIGH = ["**/auth/**", "**/migration*/**", ".github/workflows/**"]

GOOD = """\
### Goal
Add `--json` output

### Acceptance criteria
- `agentintern audit --json` output contains a `stage` field
- returns stage = S0 when CLAUDE.md is missing

### Scope
- src/agentintern/audit.py
"""


def test_routine_when_criteria_observable():
    r = classify(GOOD, "S2", HIGH)
    assert r.verdict == "routine", r.reasons
    assert r.risk == "low"


def test_no_criteria_is_complex():
    r = classify("### Goal\nmake it better\n", "S4", HIGH)
    assert r.verdict == "complex"
    assert NO_CRITERIA in r.reasons


def test_vague_criterion_gets_rewrite_suggestion():
    r = classify("## Acceptance criteria\n- the UI is more user friendly\n", "S4", HIGH)
    assert r.verdict == "complex"
    assert r.criteria[0].automatable == "no"
    assert r.suggestions


def test_high_risk_path_needs_s3_and_human_review():
    body = GOOD.replace("src/agentintern/audit.py", "src/auth/login.py")
    r = classify(body, "S2", HIGH)
    assert r.risk == "high" and r.human_code_review
    assert r.required_stage == "S3" and r.verdict == "complex"
    assert classify(body, "S3", HIGH).verdict == "routine"


def test_ui_criteria_need_s3():
    body = "## Acceptance criteria\n- the list page shows 10 rows in the browser\n"
    assert classify(body, "S2", HIGH).required_stage == "S3"


@pytest.mark.parametrize("criterion", [
    "`make build` returns exit code 0",
    "the response contains the required field",
    "the guide file lists every command",
    "the test suite returns exit code 0",
    "git shows no unstaging message",
    "the `.browserslistrc` file contains a target",
])
def test_keyword_inside_another_word_does_not_need_s3(criterion):
    assert classify(f"## Acceptance criteria\n- {criterion}\n", "S2", HIGH).required_stage == "S2"


@pytest.mark.parametrize("criterion", [
    "the UI shows 10 rows",
    "the ui shows 10 rows",
    "the GUI shows 10 rows",
    "the WebUI shows 10 rows",
    "the webui shows 10 rows",
    "the output shows in both browsers",
    "the e2e test passes",
    "`staging_url` returns 200",
    "調整UI樣式後列出 10 列",
    "畫面顯示 10 列",
])
def test_integration_keyword_as_a_word_needs_s3(criterion):
    assert classify(f"## Acceptance criteria\n- {criterion}\n", "S2", HIGH).required_stage == "S3"


def test_issue_form_plain_text_block():
    body = "### Acceptance criteria\n\noutput contains a stage field\n\n### Scope\n\n_No response_\n"
    r = classify(body, "S2", HIGH)
    assert len(r.criteria) == 1 and r.verdict == "routine"


def test_classify_comment_twice_leaves_one_comment_with_latest_result(cfg, alm, monkeypatch):
    from agentintern.cli import classify as cli_classify

    t = alm.create("Spec", GOOD)
    alm.comment(t.id, "unrelated human comment")
    monkeypatch.setattr(cli_classify, "get_alm", lambda _cfg: alm)
    args = type("A", (), {"task": t.id, "file": None, "paths": None, "stage": "S2", "json": False,
                          "comment": True, "label": False})()
    cli_classify.cmd_classify(args, cfg)
    alm.edit_comment(t.id, alm.get(t.id).comments[-1].id, alm.get(t.id).comments[-1].body + "\nstale")
    cli_classify.cmd_classify(args, cfg)
    bodies = [c.body for c in alm.get(t.id).comments]
    assert len(bodies) == 2
    assert bodies[0] == "unrelated human comment"
    assert "stale" not in bodies[1] and "agentintern:classify" in bodies[1]


def test_github_edit_comment_patches_the_comment_by_numeric_id():
    import json

    from agentintern.alm import GitHubALM

    calls = []
    g = GitHubALM("o/r", runner=lambda args, stdin=None: calls.append((args, stdin)) or "")
    g.edit_comment("5", "99", "new")
    args, stdin = calls[0]
    assert args[:3] == ["api", "-X", "PATCH"] and "repos/o/r/issues/comments/99" in args
    assert json.loads(stdin) == {"body": "new"}


@pytest.mark.parametrize("line, hit", [
    ("pyproject.toml（do-not-touch：需人工 code review）", "pyproject.toml"),
    (".github/workflows/agent.yml (do-not-touch: review)", ".github/workflows/agent.yml"),
    ("src/a.py、.github/workflows/ci.yml", ".github/workflows/ci.yml"),
    ("src/a.py, pyproject.toml", "pyproject.toml"),
    ("src/a.py pyproject.toml", "pyproject.toml"),
])
def test_sensitive_path_found_in_annotated_or_multi_path_scope(line, hit):
    r = classify(f"## Scope\n- {line}\n", "S3", ["pyproject.toml", ".github/workflows/**"])
    assert r.risk == "high"
    assert hit in match_risk([line], ["pyproject.toml", ".github/workflows/**"])


def test_scope_without_sensitive_path_stays_low():
    assert classify("## Scope\n- src/a.py（說明：改邏輯）\n", "S3", ["pyproject.toml"]).risk == "low"


def _classify_args(task, paths=None, comment=True):
    return type("A", (), {"task": task, "file": None, "paths": paths, "stage": "S2", "json": False,
                          "comment": comment, "label": False})()


def _risk_labels(alm, cfg, task_id):
    return [x for x in alm.get(task_id).labels if x in {cfg.labels[f"risk_{r}"] for r in ("low", "medium", "high")}]


def test_classify_comment_sets_single_risk_label_and_replaces_on_change(cfg, alm, monkeypatch):
    from agentintern.cli import classify as cli_classify

    t = alm.create("Spec", GOOD)
    monkeypatch.setattr(cli_classify, "get_alm", lambda _cfg: alm)
    cli_classify.cmd_classify(_classify_args(t.id), cfg)
    assert _risk_labels(alm, cfg, t.id) == [cfg.labels["risk_low"]]
    cli_classify.cmd_classify(_classify_args(t.id, paths=[".github/workflows/ci.yml"]), cfg)
    assert _risk_labels(alm, cfg, t.id) == [cfg.labels["risk_high"]]


def test_classify_without_comment_leaves_labels(cfg, alm, monkeypatch):
    from agentintern.cli import classify as cli_classify

    t = alm.create("Spec", GOOD)
    monkeypatch.setattr(cli_classify, "get_alm", lambda _cfg: alm)
    cli_classify.cmd_classify(_classify_args(t.id, comment=False), cfg)
    assert alm.get(t.id).labels == []


def test_ensure_labels_includes_risk_labels(cfg):
    from agentintern import workflow

    colors = workflow.label_colors(cfg.labels)
    assert {"risk:low", "risk:medium", "risk:high"} <= set(colors)


PREREQ_BODY = GOOD + """
**Prerequisites**
- create a dedicated bot identity
- set `AGENTINTERN_BOT_TOKEN`

### Roadmap
v0.2
"""

GOOD_MARKDOWN_EN = """\
## Classification: 🟢 routine → can be labeled agent-ready

- Risk: **low**
- Required stage: S2; repo is at: S3
- Task type: **feature**

| Acceptance criterion | Automatable | Reason |
|---|---|---|
| `agentintern audit --json` output contains a `stage` field | ✅ | has an observable output/state |
| returns stage = S0 when CLAUDE.md is missing | ✅ | has an observable output/state |

**Reasons**
- all acceptance criteria are automatable and the repo stage is sufficient

<!-- agentintern:classify verdict=routine risk=low type=feature -->"""


def test_prerequisites_block_routine_verdict():
    r = classify(PREREQ_BODY, "S3", HIGH)
    assert r.verdict == "complex"
    assert r.prerequisites == ["create a dedicated bot identity", "set `AGENTINTERN_BOT_TOKEN`"]
    md = r.to_markdown()
    assert "create a dedicated bot identity" in md
    assert "can be labeled agent-ready" not in md


def test_prerequisites_chinese_heading():
    body = GOOD + "\n### 前置條件\n- 先建立專用 bot 身分\n"
    r = classify(body, "S3", HIGH, language="zh-TW")
    assert r.verdict == "complex"
    assert "先建立專用 bot 身分" in r.to_markdown()


def test_no_prerequisites_output_unchanged():
    assert classify(GOOD, "S3", HIGH).to_markdown() == GOOD_MARKDOWN_EN


ISSUE_44_BODY = GOOD + """
**前置條件**：專用的 agent 身分（GitHub App、`AGENTINTERN_BOT_TOKEN`、`alm.agent_login`）需先由維護者建立。

### Roadmap
v0.2
"""


def test_inline_prerequisite_from_issue_44_body():
    r = classify(ISSUE_44_BODY, "S3", HIGH)
    assert r.verdict == "complex"
    assert r.prerequisites == ["專用的 agent 身分（GitHub App、`AGENTINTERN_BOT_TOKEN`、`alm.agent_login`）需先由維護者建立。"]


def test_inline_prerequisite_english_with_following_items():
    body = GOOD + "\n**Prerequisites**: a bot identity must exist.\n- set the token\n\n### Roadmap\nv0.2\n"
    r = classify(body, "S3", HIGH)
    assert r.verdict == "complex"
    assert r.prerequisites == ["a bot identity must exist.", "set the token"]


def test_prerequisites_word_in_prose_is_not_a_label():
    body = GOOD + "\nPrerequisites are fine here.\n"
    assert classify(body, "S3", HIGH).prerequisites == []


LOCKFILES = [
    "package-lock.json", "npm-shrinkwrap.json", "pnpm-lock.yaml", "yarn.lock", "bun.lock", "bun.lockb",
    "uv.lock", "poetry.lock", "Pipfile.lock", "Cargo.lock", "go.sum", "Gemfile.lock", "composer.lock",
]


@pytest.fixture(params=["built-in", "init"])
def default_high_paths(request, repo):
    if request.param == "init":
        scaffold.init(repo)
    return config.load(repo)["risk"]["high_paths"]


@pytest.mark.parametrize("directory", ["", "web/"])
@pytest.mark.parametrize("lockfile", LOCKFILES)
def test_lockfile_in_scope_is_high_risk_by_default(default_high_paths, lockfile, directory):
    body = GOOD.replace("src/agentintern/audit.py", directory + lockfile)
    assert classify(body, "S2", default_high_paths).risk == "high"


def test_manifest_without_lockfile_is_not_high_risk_by_default(default_high_paths):
    body = GOOD.replace("src/agentintern/audit.py", "package.json\n- test/audit.test.js")
    assert classify(body, "S2", default_high_paths).risk == "low"


@pytest.mark.parametrize("sentence", ["This needs no new dependency.", "No new dependency.", "這次不新增依賴。"])
def test_saying_there_is_no_new_dependency_is_not_high_risk(sentence):
    assert classify(GOOD.replace("### Goal\n", f"### Goal\n{sentence}\n"), "S2", HIGH).risk == "low"


@pytest.mark.parametrize("sentence", [
    "Uses a new dependency.", "We add dependency x.", "新增依賴 x。", "不新增依賴到 core。外掛要新增依賴 x。",
])
def test_saying_there_is_a_new_dependency_is_high_risk(sentence):
    assert classify(GOOD.replace("### Goal\n", f"### Goal\n{sentence}\n"), "S2", HIGH).risk == "high"
