from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from pathlib import Path

from ..premises import PREMISE_HINTS, STAGE_DESC, STAGES, Premise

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

    @property
    def gaps(self) -> list[Check]:
        order = {s: i for i, s in enumerate(STAGES)}
        return sorted([c for c in self.checks if c.status != PASS], key=lambda c: order[c.required_for_stage])

    def to_dict(self) -> dict:
        return {
            "root": self.root,
            "stage": self.stage,
            "stage_desc": STAGE_DESC[self.stage],
            "weakest": self.weakest,
            "checks": [c.to_dict() for c in self.checks],
            "gaps": [c.id for c in self.gaps],
        }

    def to_json(self) -> str:
        return json.dumps(self.to_dict(), ensure_ascii=False, indent=2)

    def to_markdown(self) -> str:
        lines = [
            f"# Readiness audit: {Path(self.root).name}",
            "",
            f"**Stage: {self.stage}** ({STAGE_DESC[self.stage]})  Weakest premise: {', '.join(self.weakest) or '—'}",
            "",
            "| Premise | Check | Status | Evidence | Needed for |",
            "|---|---|---|---|---|",
        ]
        for c in self.checks:
            lines.append(
                f"| {c.premise.value} | {c.title} | {ICON[c.status]} | {c.evidence or '—'} | {c.required_for_stage} |"
            )
        if self.gaps:
            lines += ["", "## Gaps (ordered by impact, ready to file as infrastructure tickets)", ""]
            for i, c in enumerate(self.gaps, 1):
                lines.append(f"{i}. [{c.required_for_stage} | {c.premise.value}] {c.title} → {PREMISE_HINTS[c.premise]}")
        return "\n".join(lines)
