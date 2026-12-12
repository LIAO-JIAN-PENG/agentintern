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

PREMISE_HINTS: dict[Premise, str] = {
    Premise.KNOWLEDGE: "add CLAUDE.md / AGENTS.md, ADRs, a glossary",
    Premise.ENVIRONMENT: "add a one-command dev-up, .worktreeinclude, seed data",
    Premise.VERIFICATION: "auto-deploy after merge, E2E tests, a verify report generator",
    Premise.PERMISSION: "request a dedicated agent identity with least-privilege scopes",
    Premise.FEEDBACK: "route CI failures / review comments back to the agent, detect stuck tasks",
    Premise.REQUIREMENT: "send the spec back: add automatically verifiable acceptance criteria (not an agent failure)",
}

STAGES = ["S0", "S1", "S2", "S3", "S4", "S5"]

STAGE_DESC = {
    "S0": "chat: answers questions, writes snippets",
    "S1": "reads: understands the repo, work items and logs, produces analysis",
    "S2": "builds and tests: builds in a worktree, runs unit tests, opens PRs",
    "S3": "verifies: auto-deployed test environment, E2E, verify reports",
    "S4": "closed loop: CI failures and review comments flow back automatically; humans only review evidence",
    "S5": "scale: parallel agents, autonomy raised or lowered by data",
}

STAGE_CAN_DISPATCH = {
    "S0": "no dispatch; use it only to shape specs and ask questions",
    "S1": "code analysis, first-pass triage, docs and release drafts (no code changes)",
    "S2": "small changes whose acceptance can be proven by unit tests",
    "S3": "routine feature work and bug fixes (with a verify report)",
    "S4": "routine tasks fully closed-loop; high risk still needs human code review",
    "S5": "parallel agents; autonomy adjusted by data",
}


def stage_index(stage: str) -> int:
    return STAGES.index(stage.upper())
