---
name: blocked-report
description: When a task cannot proceed, produce a structured blocked report (instead of "I can't"). Always use it before stopping because of a permission, environment, verification or unclear-requirement obstacle.
---

# Blocked report

"I can't" is not a valid end state. Before stopping, write `.agentintern/out/blocked.json`:

```json
{
  "kind": "blocked",
  "task": "#12",
  "category": "verification",
  "stuck_at": "one sentence: where you are stuck and why you cannot continue",
  "tried": [
    {"step": "what you did", "result": "the result (with a log path or error code)"}
  ],
  "needs": "who must provide what before you can continue",
  "done": ["work already finished and pushed, e.g. PR #31 (awaiting verification)"],
  "next_step": "once a human provides `needs`, how the agent continues"
}
```

## Rules

- `category` must be **exactly one** of six: knowledge | environment | verification | permission | feedback | requirement.
  - Cannot find commands, misread the architecture → knowledge
  - Services won't start, missing .env, port conflicts → environment
  - Cannot confirm the result is correct, needs a manual deploy → verification
  - 403, no access, resource unreachable → permission
  - No CI result or review comments arrived → feedback
  - Vague acceptance criteria, unclear scope → requirement (not an agent failure; the spec is the problem)
- **Commit and push** whatever is finished anyway and list it in `done`; never throw it away.
- List at least one `tried`; stopping without trying is not acceptable.
- When done, run `agentintern report validate`; once it passes, `agentintern report post .agentintern/out/blocked.json`.

## Language

Run `agentintern language` (default `en`) and write everything a human reads in that language: the PR description,
issue comments, and free-text report fields such as `stuck_at`, `needs`, `note` and `anomalies`. Keep the machine
contract in English: JSON keys, enum values (`pass`, `blocked`, `high`, premise categories), markers, labels and
branch names. Acceptance criteria are copied verbatim from the issue, never translated.
