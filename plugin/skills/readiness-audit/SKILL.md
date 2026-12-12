---
name: readiness-audit
description: Audit a repo's readiness for coding agents across six premises (knowledge, environment, verification, permission, feedback, requirement), rate it S0–S5 and list the gaps. Use when the user asks for an audit, readiness, or "what stage is this repo at". Read-only.
---

# Readiness audit

You are an agent-development maturity auditor. **Read-only** (no commits, no file changes).

## Steps

1. Run the deterministic checks first: `agentintern audit --json`. This is the baseline; never overturn its ❌, only add to it.
2. For each premise, add the parts that need judgment or actually running things:
   - **knowledge**: does the architecture section in CLAUDE.md match the real directories? Compare 2 modules.
   - **environment**: actually run dev-up and the build; record commands, duration, result (on failure, attach the last 30 log lines).
   - **verification**: actually run the test command; record pass/fail counts. Do the tests verify behavior (not just smoke tests)?
   - **permission**: what identity does the agent use on the ALM? Any personal accounts or personal tokens?
   - **feedback**: do CI failures and review comments reach the agent?
   - **requirement**: sample the last 10 issues; how many have automatically verifiable acceptance criteria?
3. Mark each item ✅ / ❌ / ⚠️ **with evidence** (file paths, command output). When unsure, mark ⚠️; do not guess.
4. The stage is set by the weakest premise: if any S(n) condition fails, stop at S(n-1).

## Output

- Current stage and weakest premise
- A table of the six premises (status | evidence | gap → action)
- The gap list ordered by impact; write each item so it can be filed directly as an issue (title + acceptance criteria)

## Language

Run `agentintern language` (default `en`) and write everything a human reads in that language: the PR description,
issue comments, and free-text report fields such as `stuck_at`, `needs`, `note` and `anomalies`. Keep the machine
contract in English: JSON keys, enum values (`pass`, `blocked`, `high`, premise categories), markers, labels and
branch names. Acceptance criteria are copied verbatim from the issue, never translated.
