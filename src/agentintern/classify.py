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

    def to_dict(self) -> dict:
        return asdict(self)

    def to_json(self) -> str:
        return json.dumps(self.to_dict(), ensure_ascii=False, indent=2)

    def to_markdown(self) -> str:
        say = partial(i18n.t, self.language)
        icon = {"yes": "✅", "no": "❌", "unsure": "⚠️"}
        review = say("classify.needs_review") if self.human_code_review else ""
        lines = [
            say("classify.heading", verdict=say(f"classify.verdict.{self.verdict}")),
            "",
            say("classify.risk", risk=say(f"risk.{self.risk}"), review=review),
            say("classify.stage", required=self.required_stage, repo=self.repo_stage),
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
        return f"{text}\n\n{marker('classify', verdict=self.verdict, risk=self.risk)}"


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


def classify(body: str, repo_stage: str, high_globs: list[str], paths: list[str] | None = None,
             new_dependency: bool = False, language: str = i18n.DEFAULT) -> ClassifyResult:
    say = partial(i18n.t, language)
    crits = [judge_criterion(t, language) for t in _section(body, AC_HEADING)]
    scope = paths if paths is not None else _section(body, SCOPE_HEADING)
    scope = [s.strip("` ") for s in scope]
    risky = match_risk(scope, high_globs)
    reasons: list[str] = []
    sugg: list[str] = []

    if new_dependency or re.search(r"(新增依賴|new dependency|add dependency)", body, re.IGNORECASE):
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
    )
