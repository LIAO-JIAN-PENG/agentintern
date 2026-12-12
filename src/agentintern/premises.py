from __future__ import annotations

from enum import StrEnum


class Premise(StrEnum):
    KNOWLEDGE = "knowledge"
    ENVIRONMENT = "environment"
    VERIFICATION = "verification"
    PERMISSION = "permission"
    FEEDBACK = "feedback"
    REQUIREMENT = "requirement"

    @classmethod
    def parse(cls, value: str) -> Premise:
        v = value.strip().lower()
        v = ZH_TW_ALIASES.get(v, v)
        for p in cls:
            if v == p.value:
                return p
        raise ValueError(f"unknown premise: {value!r} (must be one of {', '.join(x.value for x in cls)})")


ZH_TW_ALIASES = {
    "知識": "knowledge",
    "環境": "environment",
    "驗證": "verification",
    "權限": "permission",
    "回饋": "feedback",
    "需求": "requirement",
}

STAGES = ["S0", "S1", "S2", "S3", "S4", "S5"]


def stage_index(stage: str) -> int:
    return STAGES.index(stage.upper())
