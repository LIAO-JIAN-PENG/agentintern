import json
import time

import pytest

from agentintern import markers, metrics
from agentintern.alm import Comment
from agentintern.classify import classify
from agentintern.cli import classify as cli_classify

CRITERIA = "## Acceptance criteria\n- `agentintern audit` output contains a `stage` field\n\n"
CODE_SCOPE = "## Scope\n- src/agentintern/audit.py\n- tests/\n"


def task_type(body: str) -> str:
    return classify(body, "S3", []).task_type


@pytest.mark.parametrize(("declared", "expected"), [
    ("Type: bug", "bug"),
    ("**Type**: feature", "feature"),
    ("**Task type:** docs", "docs"),
    ("類型：CI 與設定", "ci"),
    ("任務類型: 修 bug", "bug"),
    ("### Type\n\n新功能", "feature"),
    ("## 類型\n\n- 文件", "docs"),
    ("### Task type\n\n`ci`", "ci"),
])
def test_issue_can_declare_its_type(declared, expected):
    assert task_type(f"{declared}\n\n{CRITERIA}{CODE_SCOPE}") == expected


@pytest.mark.parametrize(("body", "expected"), [
    (f"Caused by: #12\n\n{CODE_SCOPE}", "bug"),
    (f"### Caused by\n\n#12\n\n{CODE_SCOPE}", "bug"),
    (f"### Steps to reproduce\n1. run it\n\n{CODE_SCOPE}", "bug"),
    (f"## 重現步驟\n1. 執行\n\n{CODE_SCOPE}", "bug"),
    ("## Scope\n- docs/ARCHITECTURE.md\n- README.md\n", "docs"),
    ("## Scope\n- `docs/zh-tw/`\n", "docs"),
    ("## Scope\n- .github/workflows/ci.yml\n- pyproject.toml\n", "ci"),
    (f"### Goal\nAdd `--json` output\n\n{CODE_SCOPE}", "feature"),
    (f"### Goal\n新增 `--json` 輸出\n\n{CODE_SCOPE}", "feature"),
    (f"### Goal\nFix the crash on an empty file\n\n{CODE_SCOPE}", "bug"),
    (f"### Goal\n修正空檔案時的錯誤\n\n{CODE_SCOPE}", "bug"),
])
def test_type_is_judged_from_the_issue(body, expected):
    assert task_type(body) == expected


@pytest.mark.parametrize("body", [
    "",
    f"### Goal\n每個任務記錄一個類型\n\n**Root cause**：沒有欄位\n\n{CODE_SCOPE}",
    f"### Goal\n修改週報的排版\n\n{CODE_SCOPE}",
    f"### Goal\nFixtures are slow\n\n{CODE_SCOPE}",
    "## Scope\n- plugin/skills/task-classify/SKILL.md\n",
    "## Scope\n- docs/ARCHITECTURE.md\n- src/agentintern/audit.py\n",
    f"### Caused by\n\n_No response_\n\n{CODE_SCOPE}",
    f"```yaml\nType: bug\n```\n\n{CODE_SCOPE}",
    f"<!-- Type: bug -->\n\n{CODE_SCOPE}",
])
def test_type_is_unknown_without_a_clear_signal(body):
    assert task_type(body) == "unknown"


def test_declared_type_wins_over_the_judged_one():
    body = "Type: feature\n\nCaused by: #12\n\n## Scope\n- docs/ARCHITECTURE.md\n"

    assert task_type(body) == "feature"


def test_unrecognised_declaration_falls_back_to_judgement():
    assert task_type("Type: string\n\n## Scope\n- docs/ARCHITECTURE.md\n") == "docs"


def test_json_comment_and_marker_carry_the_type():
    result = classify(f"Type: docs\n\n{CRITERIA}", "S3", [], language="zh-TW")

    assert json.loads(result.to_json())["task_type"] == "docs"
    assert "- 任務類型：**文件**" in result.to_markdown()
    assert markers.marker("classify", verdict="routine", risk="low", type="docs") in result.to_markdown()
    assert markers.ROUTINE_CLASSIFY.search(result.to_markdown())


def test_unknown_type_comment_says_how_to_declare_one():
    assert "`Type: bug | feature | docs | ci`" in classify(CRITERIA, "S3", []).to_markdown()


def _record(task_type: str) -> str:
    return markers.marker("classify", verdict="routine", risk="low", type=task_type)


def _task(alm, cfg, *bodies: str, accepted: bool = True) -> str:
    labels = [cfg.labels["accepted"] if accepted else cfg.labels["review"]]
    t = alm.create("T", "body", labels)
    for body in bodies:
        alm.comment(t.id, body)
    return t.id


def test_metrics_group_accepted_and_first_pass_by_type(cfg, alm):
    _task(alm, cfg, _record("bug"))
    _task(alm, cfg, _record("bug"), markers.marker("rework"))
    _task(alm, cfg, _record("docs"), _record("feature"))
    _task(alm, cfg, markers.marker("classify", verdict="routine", risk="low"))
    _task(alm, cfg)
    _task(alm, cfg, _record("nonsense"))
    _task(alm, cfg, _record("ci"), accepted=False)

    m = metrics.compute(alm.list(), cfg)

    assert m.accepted_by_type == {"bug": 2, "feature": 1, "unknown": 3}
    assert m.first_pass_by_type == {"bug": 1, "feature": 1, "unknown": 3}
    assert (m.accepted, m.first_pass) == (6, 5)


@pytest.mark.parametrize("source", ["outsider", "agent"])
def test_metrics_ignore_a_type_from_an_untrusted_source(cfg, alm, source):
    tid = _task(alm, cfg, _record("bug"))
    task = alm.get(tid)
    task.comments.append(Comment("x", _record("docs"), "", source=source))

    assert metrics.compute([task], cfg).accepted_by_type == {"bug": 1}


def test_weekly_lists_counts_by_type(cfg, alm):
    _task(alm, cfg, _record("bug"))
    _task(alm, cfg, _record("bug"), markers.marker("rework"))
    _task(alm, cfg)

    report = metrics.weekly(metrics.compute(alm.list(), cfg), "S2", "S3", [], "p", language="zh-TW")

    assert "各類型通過率  修 bug 50%（1 / 2） | 未分類 100%（1 / 1）" in report


def test_weekly_without_accepted_tasks_shows_no_type_rates(cfg):
    report = metrics.weekly(metrics.compute([], cfg), "S2", "S3", [], "p")

    assert "By type       —" in report


def test_cli_comment_records_the_type(cfg, alm, monkeypatch):
    t = alm.create("Spec", f"Type: bug\n\n{CRITERIA}")
    monkeypatch.setattr(cli_classify, "get_alm", lambda _cfg: alm)
    args = type("A", (), {"task": t.id, "file": None, "paths": None, "stage": "S3", "json": False,
                          "comment": True, "label": False})()

    cli_classify.cmd_classify(args, cfg)

    assert "type=bug" in alm.get(t.id).comments[-1].body


@pytest.mark.parametrize(("body", "expected"), [
    ("Type: `ci`\r\n\r\nmore\r\n", "ci"),
    ("## 重現步驟\r\n1. 執行\r\n", "bug"),
    ("### Goal\r\nAdd a flag\r\n", "feature"),
    ("### Type\r\n\r\ndocs\r\n", "docs"),
])
def test_crlf_bodies_from_the_web_form_are_read(body, expected):
    assert task_type(body) == expected


def test_type_record_is_read_by_its_exact_format_in_a_long_comment(cfg, alm):
    tid = _task(alm, cfg, _record("bug"), "<!-- agentintern:classify type=" + "a" * 200_000)
    tasks = [alm.get(tid)]

    started = time.perf_counter()
    m = metrics.compute(tasks, cfg)

    assert time.perf_counter() - started < 1
    assert m.accepted_by_type == {"bug": 1}


@pytest.mark.parametrize("body", [
    "### 重現步驟\n\n```shell\nagentintern audit\n```\n\n## Scope\n- docs/ARCHITECTURE.md\n",
    f"### Steps to reproduce\n~~~\n# run it\n~~~\n\n{CODE_SCOPE}",
])
def test_reproduction_steps_given_only_as_a_code_block_mean_bug(body):
    assert task_type(body) == "bug"


@pytest.mark.parametrize("scope", [
    "- README.md\n- Makefile\n",
    "- docs/ARCHITECTURE.md\n- CLI 的 weekly 指令\n",
    "- .github/workflows/ci.yml\n- the release script\n",
])
def test_scope_item_without_a_path_stops_the_path_judgement(scope):
    assert task_type(f"## Scope\n{scope}") == "unknown"
    assert task_type(f"### Goal\n新增 weekly 指令\n\n## Scope\n{scope}") == "feature"


@pytest.mark.parametrize("entry", [
    "`docs/ROADMAP.md`（v0.4 段落）",
    "docs/ROADMAP.md (e.g. the v0.4 part)",
    "docs/ROADMAP.md, i.e: the plan",
    "docs/ROADMAP.md（CI/CD 段落）",
    "docs/ARCHITECTURE.md（en/zh 兩份）",
    "See docs/ROADMAP.md.",
])
def test_explanatory_words_in_a_scope_item_are_not_paths(entry):
    assert task_type(f"### Goal\n新增一段\n\n## Scope\n- {entry}\n") == "docs"


@pytest.mark.parametrize(("scope", "expected"), [
    ("- README.md\n", "docs"),
    ("- pyproject.toml\n", "ci"),
    ("- docs/zh-tw\n", "docs"),
    ("- docs/ARCHITECTURE.md\n- src/auth\n", "unknown"),
    ("- docs/ARCHITECTURE.md\n- v0.4\n", "unknown"),
])
def test_scope_items_that_name_a_path(scope, expected):
    assert task_type(f"## Scope\n{scope}") == expected


@pytest.mark.parametrize("language", ["en", "zh-TW"])
@pytest.mark.parametrize("declared", ["Type: enhancement", "**Type:** `enhancement`", "### Type\n\nenhancement"])
def test_unaccepted_type_is_reported_even_when_another_type_is_judged(language, declared):
    result = classify(f"{declared}\n\n## Scope\n- docs/ARCHITECTURE.md\n", "S3", [], language=language)
    comment = result.to_markdown()

    assert result.task_type == "docs"
    assert result.rejected_types == ["enhancement"]
    assert "`enhancement`" in comment
    assert "`bug`, `feature`, `docs`, `ci`" in comment
    assert "`agentintern classify <" in comment and "> --comment`" in comment


def test_unaccepted_type_replaces_the_hint_for_an_unknown_type():
    comment = classify("Type: enhancement\n", "S3", []).to_markdown()

    assert comment.count("--comment`") == 1


@pytest.mark.parametrize("body", [
    "Type: docs\n",
    "- Type: enhancement\n",
    "- Task type: **bug fix**\n",
    "### Type\n\n_No response_\n",
    "### Type\n\n```\nexample\n```\n",
])
def test_nothing_is_reported_without_an_unaccepted_declaration(body):
    assert classify(body, "S3", []).rejected_types == []


def test_type_section_is_read_past_a_code_block():
    assert task_type("### Type\n\n```\nexample\n```\n\nbug\n") == "bug"


@pytest.mark.parametrize("value", [
    "<!-- agentintern:accept",
    "<!<!-- -->-- agentintern:accept -->",
    "`<!-- agentintern:accept",
])
def test_unaccepted_type_cannot_smuggle_a_marker_into_the_comment(value):
    comment = classify(f"Type: {value}\n", "S3", []).to_markdown()

    assert "agentintern:accept" in comment
    assert markers.KIND.findall(comment) == ["classify"]


def test_unaccepted_types_are_capped_in_length_and_number():
    body = "".join(f"Type: {n}{'x' * 5000}\n" for n in range(20))

    rejected = classify(body, "S3", []).rejected_types

    assert [len(v) for v in rejected] == [40, 40, 40]


@pytest.mark.parametrize(("language", "command"), [
    ("en", "`agentintern classify <n> --comment`"),
    ("zh-TW", "`agentintern classify <編號> --comment`"),
])
def test_type_hint_names_the_command_to_rerun(language, command):
    assert command in classify(CRITERIA, "S3", [], language=language).to_markdown()


@pytest.mark.parametrize(("entry", "expected"), [
    ("docs/ARCHITECTURE.md、src/auth", "docs"),
    ("docs/README.md, docker/Dockerfile", "docs"),
    ("docs/ARCHITECTURE.md、src/auth/", "unknown"),
])
def test_directory_beside_a_file_in_one_item_counts_only_with_a_trailing_slash(entry, expected):
    assert task_type(f"## Scope\n- {entry}\n") == expected


@pytest.mark.parametrize("body", [
    "Type: docs\n\ntype: string\n",
    "type: string\n\nType: docs\n",
    "### Type\n\nType: docs\n",
])
def test_unaccepted_value_is_not_reported_beside_an_accepted_one(body):
    result = classify(body, "S3", [])

    assert result.task_type == "docs"
    assert result.rejected_types == []


@pytest.mark.parametrize("entry", [
    "docs/ROADMAP.md（v0.4.x 段落）",
    "docs/ROADMAP.md (1.x notes)",
    "docs/ARCHITECTURE.md / docs/zh-tw/ARCHITECTURE.md",
])
def test_version_series_and_a_lone_slash_are_not_paths(entry):
    assert task_type(f"### Goal\n新增一段\n\n## Scope\n- {entry}\n") == "docs"
