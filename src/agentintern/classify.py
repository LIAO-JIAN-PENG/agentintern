from __future__ import annotations

import fnmatch
import json
import re
from dataclasses import asdict, dataclass, field
from typing import Literal

from .markers import marker
from .premises import stage_index

AC_HEADING = re.compile(r"(?im)^#{1,6}\s*(驗收條件|驗收|acceptance criteria|acceptance|ac)\s*$")
SCOPE_HEADING = re.compile(r"(?im)^#{1,6}\s*(影響範圍|變更範圍|scope|files|affected paths?)\s*$")
ANY_HEADING = re.compile(r"(?m)^#{1,6}\s+")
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
NO_CRITERIA = "no acceptance criteria"
NEEDS_INTEGRATION = re.compile(r"(畫面|頁面|ui|e2e|截圖|瀏覽器|部署|測試環境|staging|整合|跨服務|browser)", re.IGNORECASE)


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

    def to_dict(self) -> dict:
        return asdict(self)

    def to_json(self) -> str:
        return json.dumps(self.to_dict(), ensure_ascii=False, indent=2)

    def to_markdown(self) -> str:
        icon = {"yes": "✅", "no": "❌", "unsure": "⚠️"}
        v = "🟢 routine → can be labeled agent-ready" if self.verdict == "routine" else "🟠 complex → handle locally or split first"
        lines = [
            f"## Classification: {v}",
            "",
            f"- Risk: **{self.risk}**{' (needs human code review)' if self.human_code_review else ''}",
            f"- Required stage: {self.required_stage}; repo is at: {self.repo_stage}",
            "",
            "| Acceptance criterion | Automatable | Reason |",
            "|---|---|---|",
        ]
        lines += [f"| {c.text} | {icon[c.automatable]} | {c.reason} |" for c in self.criteria] or ["| (none) | ❌ | |"]
        if self.reasons:
            lines += ["", "**Reasons**", *[f"- {r}" for r in self.reasons]]
        if self.suggestions:
            lines += ["", "**Suggested rewrites**", *[f"- {s}" for s in self.suggestions]]
        lines.append(f"\n{marker('classify', verdict=self.verdict, risk=self.risk)}")
        return "\n".join(lines)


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


def judge_criterion(text: str) -> Criterion:
    low = text.lower()
    vague = [w for w in VAGUE if w in low]
    if vague and not OBSERVABLE.search(text):
        return Criterion(text, "no", f"uses the vague term \"{vague[0]}\" with no observable outcome")
    if OBSERVABLE.search(text):
        return Criterion(text, "yes", "has an observable output/state")
    return Criterion(text, "unsure", "unclear how to verify; left for the agent to judge")


def match_risk(paths: list[str], high_globs: list[str]) -> list[str]:
    hits = []
    for p in paths:
        for g in high_globs:
            if fnmatch.fnmatch(p, g) or fnmatch.fnmatch(p, g.replace("**/", "")):
                hits.append(p)
                break
    return hits


def classify(body: str, repo_stage: str, high_globs: list[str], paths: list[str] | None = None,
             new_dependency: bool = False) -> ClassifyResult:
    crits = [judge_criterion(t) for t in _section(body, AC_HEADING)]
    scope = paths if paths is not None else _section(body, SCOPE_HEADING)
    scope = [s.strip("` ") for s in scope]
    risky = match_risk(scope, high_globs)
    reasons: list[str] = []
    sugg: list[str] = []

    if new_dependency or re.search(r"(新增依賴|new dependency|add dependency)", body, re.IGNORECASE):
        risky.append("<new dependency>")
    risk = "high" if risky else ("medium" if len(scope) > MEDIUM_RISK_SCOPE else "low")
    if risky:
        reasons.append(f"touches high-risk paths: {', '.join(risky)}")

    if not crits:
        reasons.append(NO_CRITERIA)
        sugg.append("list observable outcomes under \"## Acceptance criteria\", e.g. \"running X prints Y\"")
    for c in crits:
        if c.automatable == "no":
            sugg.append(f"rewrite \"{c.text}\" as a measurable condition (a number, a state, an output)")

    required = "S2"
    if any(NEEDS_INTEGRATION.search(c.text) for c in crits):
        required = "S3"
    if risk == "high":
        required = max(required, "S3", key=stage_index)

    if stage_index(repo_stage) < stage_index(required):
        reasons.append(f"repo is at {repo_stage}, this task needs {required} (dispatching it would only come back blocked)")

    routine = (
        bool(crits)
        and all(c.automatable == "yes" for c in crits)
        and stage_index(repo_stage) >= stage_index(required)
    )
    if any(c.automatable == "no" for c in crits):
        reasons.append("some acceptance criteria cannot be verified automatically (requirement premise missing, rewrite the spec first)")
    if any(c.automatable == "unsure" for c in crits):
        reasons.append("some acceptance criteria may or may not be automatable (⚠️, left for an agent or human to judge)")
    if routine and not reasons:
        reasons.append("all acceptance criteria are automatable and the repo stage is sufficient")

    return ClassifyResult(
        verdict="routine" if routine else "complex",
        risk=risk,
        required_stage=required,
        repo_stage=repo_stage,
        human_code_review=(risk == "high"),
        criteria=crits,
        reasons=reasons,
        suggestions=sugg,
    )
