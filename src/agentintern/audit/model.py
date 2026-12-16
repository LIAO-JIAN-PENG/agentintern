from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from functools import partial
from pathlib import Path

from .. import i18n
from ..premises import STAGES, Premise

PASS, FAIL, WARN = "pass", "fail", "warn"
ICON = {PASS: "✅", FAIL: "❌", WARN: "⚠️"}


@dataclass
class Check:
    id: str
    premise: Premise
    required_for_stage: str
    title: str
    status: str = FAIL
    evidence: str = ""
    hint: str = ""

    def to_dict(self) -> dict:
        d = asdict(self)
        d["premise"] = self.premise.value
        d["stage"] = d.pop("required_for_stage")
        return d


@dataclass
class AuditResult:
    root: str
    stage: str
    weakest: list[str]
    checks: list[Check] = field(default_factory=list)
    language: str = i18n.DEFAULT
    evidence_verified: bool = False

    @property
    def gaps(self) -> list[Check]:
        order = {s: i for i, s in enumerate(STAGES)}
        return sorted([c for c in self.checks if c.status != PASS], key=lambda c: order[c.required_for_stage])

    def to_dict(self) -> dict:
        return {
            "root": self.root,
            "stage": self.stage,
            "stage_desc": i18n.t(self.language, f"stage.desc.{self.stage}"),
            "weakest": self.weakest,
            "evidence_verified": self.evidence_verified,
            "checks": [c.to_dict() for c in self.checks],
            "gaps": [c.id for c in self.gaps],
        }

    def to_json(self) -> str:
        return json.dumps(self.to_dict(), ensure_ascii=False, indent=2)

    def to_markdown(self) -> str:
        say = partial(i18n.t, self.language)
        weakest = ", ".join(self.weakest) or "—"
        lines = [
            say("audit.title", name=Path(self.root).name),
            "",
            say("audit.summary", stage=self.stage, desc=say(f"stage.desc.{self.stage}"), weakest=weakest),
            "",
            say("audit.table_header"),
            "|---|---|---|---|---|",
        ]
        for c in self.checks:
            lines.append(
                f"| {c.premise.value} | {c.title} | {ICON[c.status]} | {c.evidence or '—'} | {c.required_for_stage} |"
            )
        if self.gaps:
            lines += ["", say("audit.gaps_heading"), ""]
            for i, c in enumerate(self.gaps, 1):
                lines.append(f"{i}. [{c.required_for_stage} | {c.premise.value}] {c.title} → {c.hint}")
        if not self.evidence_verified:
            lines += ["", say("audit.config_only")]
        return "\n".join(lines)
