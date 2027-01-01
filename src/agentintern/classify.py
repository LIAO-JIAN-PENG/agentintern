from __future__ import annotations

import fnmatch
import json
import re
from dataclasses import asdict, dataclass, field
from functools import partial
from typing import Literal

from . import i18n
from .markers import defuse, marker
from .premises import stage_index

AC_HEADING = re.compile(r"(?im)^#{1,6}\s*(驗收條件|驗收|acceptance criteria|acceptance|ac)\s*$")
SCOPE_HEADING = re.compile(r"(?im)^#{1,6}\s*(影響範圍|變更範圍|scope|files|affected paths?)\s*$")
ANY_HEADING = re.compile(r"(?m)^#{1,6}\s+")
PREREQ_LABEL = re.compile(
    r"(?im)^(?:#{1,6}[ \t]*|\*\*[ \t]*)(?:前置條件|前提條件|prerequisites?)"
    r"(?:[ \t]*[:：])?(?:[ \t]*\*\*)?(?:[ \t]*[:：])?(?=[ \t]*$|(?<=[:：*])[ \t]*\S)[ \t]*(?P<inline>.*)$"
)
BOLD_LABEL = re.compile(r"^\*\*[^*]+\*\*\s*[:：]?\s*$")
ITEM = re.compile(r"^\s*(?:[-*+]|\d+[.)])\s+(?:\[[ xX]\]\s+)?(.+?)\s*$")

VAGUE = ["好用", "體驗", "一樣好", "順手", "合理", "適當", "優化", "改善", "盡量", "美觀", "順暢", "友善", "快一點", "更好", "正常運作",
         "user friendly", "intuitive", "better", "nice", "properly", "as expected", "clean up"]
OBSERVABLE = re.compile(
    r"(回傳|回應|顯示|輸出|寫入|建立|刪除|狀態碼|status|http\s*\d{3}|\b\d{3}\b|log|錯誤訊息|exit code|"
    r"測試|test|等於|==|>=|<=|不超過|至少|包含|contains|returns?|shows?|emits?|json|欄位|field|"
    r"label|comment|檔案|file|指令|command|ms\b|秒|狀態|列出|`[^`]+`)",
    re.IGNORECASE,
)
TaskType = Literal["bug", "feature", "docs", "ci", "unknown"]
TASK_TYPES: tuple[TaskType, ...] = ("bug", "feature", "docs", "ci")
UNKNOWN_TYPE: TaskType = "unknown"
TYPE_ALIASES: dict[str, TaskType] = {
    "bug": "bug", "bug fix": "bug", "修 bug": "bug", "修bug": "bug",
    "feature": "feature", "新功能": "feature",
    "docs": "docs", "documentation": "docs", "文件": "docs",
    "ci": "ci", "ci and config": "ci", "ci 與設定": "ci", "ci與設定": "ci",
}
TYPE_NAME = r"(?:task type|type|任務類型|類型)"
TYPE_LINE = re.compile(rf"(?im)^(?:\*\*)?{TYPE_NAME}(?:\*\*)?[ \t]*[:：](?:\*\*)?[ \t]*(?P<value>.+)$")
TYPE_HEADING = re.compile(rf"(?im)^#{{1,6}}[ \t]*{TYPE_NAME}[ \t]*$")
NOT_PROSE = re.compile(r"(?ms)^[ \t]*(```|~~~).*?^[ \t]*\1[ \t]*$|<!--.*?-->")
CAUSED_BY_RE = re.compile(
    r"(?im)^(?:caused by:[ \t]*(?=#)|### caused by\s+(?=#?\d))(#?\d+(?:[ \t]*,[ \t]*#?\d+)*)"
)
REPRO_HEADING = re.compile(r"(?im)^#{1,6}[ \t]*(?:steps to reproduce|reproduction|重現步驟|重現方式)[ \t]*$")
GOAL_HEADING = re.compile(r"(?im)^#{1,6}[ \t]*(?:goal|目標)[ \t]*$")
BUG_VERB = re.compile(r"(?i)^(?:修正|修復|修掉|修好|修\s*bug|fix\b)")
FEATURE_VERB = re.compile(r"(?i)^(?:新增|加入|支援|(?:add|support|introduce|implement)\b)")
NEW_DEPENDENCY = re.compile(r"(?i)(?<!不)新增依賴|(?<!\bno )new dependency|add dependency")
CONFIG_FILE = re.compile(r"(?:^|/)[^/]*\.(?:toml|ya?ml|cfg|ini)$")
FILE_EXTENSION = re.compile(r"\.[A-Za-z][A-Za-z0-9_]*$")
DOTTED_PROSE = re.compile(r"(?:[A-Za-z]\.)+[A-Za-z]|[vV]?\d+(?:\.\d+)*\.[xX]")
REJECTED_TYPE_LENGTH = 40
REJECTED_TYPES_SHOWN = 3
MEDIUM_RISK_SCOPE = 5
NO_CRITERIA = i18n.t(i18n.DEFAULT, "classify.reason.no_criteria")
NEEDS_INTEGRATION = re.compile(
    r"畫面|頁面|截圖|瀏覽器|部署|測試環境|整合|跨服務|(?<![a-z0-9])(?:(?:g|web)?uis?|browsers?|e2e|staging)(?![a-z0-9])",
    re.IGNORECASE,
)


@dataclass
class Criterion:
    text: str
    automatable: Literal["yes", "no", "unsure"]
    reason: str = ""


@dataclass
class ClassifyResult:
    verdict: Literal["routine", "complex"]
    risk: Literal["low", "medium", "high"]
    required_stage: str
    repo_stage: str
    human_code_review: bool
    criteria: list[Criterion] = field(default_factory=list)
    reasons: list[str] = field(default_factory=list)
    suggestions: list[str] = field(default_factory=list)
    prerequisites: list[str] = field(default_factory=list)
    language: str = i18n.DEFAULT
    task_type: TaskType = UNKNOWN_TYPE
    rejected_types: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return asdict(self)

    def to_json(self) -> str:
        return json.dumps(self.to_dict(), ensure_ascii=False, indent=2)

    def to_markdown(self) -> str:
        say = partial(i18n.t, self.language)
        icon = {"yes": "✅", "no": "❌", "unsure": "⚠️"}
        review = say("classify.needs_review") if self.human_code_review else ""
        hint = say("classify.type_hint") if self.task_type == UNKNOWN_TYPE and not self.rejected_types else ""
        rejected = ", ".join(f"`{v}`" for v in self.rejected_types)
        warning = [say("classify.type_rejected", values=rejected)] if rejected else []
        lines = [
            say("classify.heading", verdict=say(f"classify.verdict.{self.verdict}")),
            "",
            say("classify.risk", risk=say(f"risk.{self.risk}"), review=review),
            say("classify.stage", required=self.required_stage, repo=self.repo_stage),
            say("classify.type", task_type=say(f"task_type.{self.task_type}"), hint=hint),
            *warning,
            "",
            say("classify.table_header"),
            "|---|---|---|",
        ]
        lines += [f"| {c.text} | {icon[c.automatable]} | {c.reason} |" for c in self.criteria] or [f"| {say('common.none')} | ❌ | |"]
        if self.reasons:
            lines += ["", say("classify.reasons_heading"), *[f"- {r}" for r in self.reasons]]
        if self.prerequisites:
            lines += ["", say("classify.prerequisites_heading"), *[f"- {p}" for p in self.prerequisites]]
        if self.suggestions:
            lines += ["", say("classify.suggestions_heading"), *[f"- {s}" for s in self.suggestions]]
        text = defuse("\n".join(lines))
        record = marker("classify", verdict=self.verdict, risk=self.risk, type=self.task_type)
        return f"{text}\n\n{record}"


def _section(body: str, heading: re.Pattern) -> list[str]:
    m = heading.search(body)
    if not m:
        return []
    rest = body[m.end():]
    nxt = ANY_HEADING.search(rest)
    block = rest[: nxt.start()] if nxt else rest
    items = []
    for line in block.splitlines():
        im = ITEM.match(line)
        if im:
            items.append(im.group(1).strip())
        elif line.strip() and not items and not line.strip().startswith(("_", "<!--")):
            items.append(line.strip())
    return [i for i in items if i.lower() not in ("_no response_", "n/a", "無")]


def prerequisites(body: str) -> list[str]:
    m = PREREQ_LABEL.search(body)
    if not m:
        return []
    items = [m.group("inline").strip()] if m.group("inline").strip() else []
    for line in body[m.end():].splitlines():
        if ANY_HEADING.match(line) or BOLD_LABEL.match(line.strip()):
            break
        im = ITEM.match(line)
        text = im.group(1).strip() if im else line.strip()
        if text and not text.startswith("<!--"):
            items.append(text)
    return items


def acceptance_criteria(body: str) -> list[str]:
    return _section(body, AC_HEADING)


def scope_entries(body: str) -> list[str]:
    return _section(body, SCOPE_HEADING)


def judge_criterion(text: str, language: str = i18n.DEFAULT) -> Criterion:
    say = partial(i18n.t, language)
    low = text.lower()
    vague = [w for w in VAGUE if w in low]
    if vague and not OBSERVABLE.search(text):
        return Criterion(text, "no", say("classify.criterion.vague", term=vague[0]))
    if OBSERVABLE.search(text):
        return Criterion(text, "yes", say("classify.criterion.observable"))
    return Criterion(text, "unsure", say("classify.criterion.unsure"))


PATH_SEPARATORS = re.compile(r"[\s,;、，；()（）:：]+")


def path_tokens(entries: list[str]) -> list[str]:
    return [t for e in entries for t in PATH_SEPARATORS.split(e.replace("`", " ")) if t]


def match_risk(paths: list[str], high_globs: list[str]) -> list[str]:
    hits = []
    for p in path_tokens(paths):
        for g in high_globs:
            if fnmatch.fnmatch(p, g) or fnmatch.fnmatch(p, g.replace("**/", "")):
                hits.append(p)
                break
    return hits


def _declared_types(body: str) -> tuple[TaskType | None, list[str]]:
    text = NOT_PROSE.sub("", body.replace("\r\n", "\n"))
    values = [m.group("value") for m in TYPE_LINE.finditer(text)] + _section(text, TYPE_HEADING)[:1]
    names = [" ".join(v.replace("`", "").strip(" \t*_.。").split()) for v in values]
    accepted = next((TYPE_ALIASES[n.lower()] for n in names if n.lower() in TYPE_ALIASES), None)
    if accepted:
        return accepted, []
    rejected = dict.fromkeys(n[:REJECTED_TYPE_LENGTH] for n in names if n)
    return None, list(rejected)[:REJECTED_TYPES_SHOWN]


def _is_docs_path(path: str) -> bool:
    return path.startswith("docs/") or path.endswith("README.md") or ("/" not in path and path.endswith(".md"))


def _is_ci_path(path: str) -> bool:
    return path.startswith(".github/") or bool(CONFIG_FILE.search(path))


def _is_file_or_directory(token: str) -> bool:
    return token.endswith("/") or bool(FILE_EXTENSION.search(token) and not DOTTED_PROSE.fullmatch(token))


def _entry_paths(entry: str) -> list[str]:
    words = (t.removeprefix("./").rstrip(".。") for t in path_tokens([entry]))
    tokens = [t for t in words if t.strip("/")]
    return [t for t in tokens if _is_file_or_directory(t)] or [t for t in tokens if "/" in t]


def _scope_paths(scope: list[str]) -> list[str]:
    per_entry = [_entry_paths(e) for e in scope]
    return [p for found in per_entry for p in found] if all(per_entry) else []


def judge_task_type(body: str, scope: list[str]) -> TaskType:
    text = NOT_PROSE.sub(lambda m: "code" if m[1] else "", body.replace("\r\n", "\n"))
    if CAUSED_BY_RE.search(text) or _section(text, REPRO_HEADING):
        return "bug"
    paths = _scope_paths(scope)
    if paths and all(map(_is_docs_path, paths)):
        return "docs"
    if paths and all(map(_is_ci_path, paths)):
        return "ci"
    goal = next(iter(_section(text, GOAL_HEADING)), "")
    if BUG_VERB.match(goal):
        return "bug"
    return "feature" if FEATURE_VERB.match(goal) else UNKNOWN_TYPE


def classify(body: str, repo_stage: str, high_globs: list[str], paths: list[str] | None = None,
             new_dependency: bool = False, language: str = i18n.DEFAULT) -> ClassifyResult:
    say = partial(i18n.t, language)
    crits = [judge_criterion(t, language) for t in _section(body, AC_HEADING)]
    scope = paths if paths is not None else _section(body, SCOPE_HEADING)
    scope = [s.strip("` ") for s in scope]
    declared_type, rejected_types = _declared_types(body)
    risky = match_risk(scope, high_globs)
    reasons: list[str] = []
    sugg: list[str] = []

    if new_dependency or NEW_DEPENDENCY.search(body):
        risky.append("<new dependency>")
    risk = "high" if risky else ("medium" if len(scope) > MEDIUM_RISK_SCOPE else "low")
    if risky:
        reasons.append(say("classify.reason.high_risk", paths=", ".join(risky)))

    if not crits:
        reasons.append(say("classify.reason.no_criteria"))
        sugg.append(say("classify.suggest.add_criteria"))
    for c in crits:
        if c.automatable == "no":
            sugg.append(say("classify.suggest.rewrite", text=c.text))

    required = "S2"
    if any(NEEDS_INTEGRATION.search(c.text) for c in crits):
        required = "S3"
    if risk == "high":
        required = max(required, "S3", key=stage_index)

    if stage_index(repo_stage) < stage_index(required):
        reasons.append(say("classify.reason.stage_too_low", repo=repo_stage, required=required))

    prereqs = prerequisites(body)
    if prereqs:
        reasons.append(say("classify.reason.prerequisites"))

    routine = (
        not prereqs
        and bool(crits)
        and all(c.automatable == "yes" for c in crits)
        and stage_index(repo_stage) >= stage_index(required)
    )
    if any(c.automatable == "no" for c in crits):
        reasons.append(say("classify.reason.not_automatable"))
    if any(c.automatable == "unsure" for c in crits):
        reasons.append(say("classify.reason.unsure"))
    if routine and not reasons:
        reasons.append(say("classify.reason.ok"))

    return ClassifyResult(
        verdict="routine" if routine else "complex",
        risk=risk,
        required_stage=required,
        repo_stage=repo_stage,
        human_code_review=(risk == "high"),
        criteria=crits,
        reasons=reasons,
        suggestions=sugg,
        prerequisites=prereqs,
        language=language,
        task_type=declared_type or judge_task_type(body, scope),
        rejected_types=rejected_types,
    )
