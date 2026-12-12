---
name: task-classify
description: Before dispatch, decide whether a task is routine (can go to a remote agent) or complex (handle locally or split first), and suggest spec rewrites. Judges only; never implements.
---

# Classification

1. Run `agentintern classify <issue> --json` first to get the deterministic verdict (acceptance criteria, risky paths, stage).
2. Judge each acceptance criterion marked ⚠️ (unsure): can a test, screenshot or log verify it automatically?
3. Judge risk: touching auth, migrations, CI/Helm or adding a dependency → high risk (can be dispatched, but needs human code review).
4. Compare with the repo stage (`agentintern audit`): S2 dispatches only changes provable by unit tests; UI/integration verification needs S3.
5. Output: routine / complex, reasons, missing acceptance criteria, and **rewritten acceptance criteria** ready to paste back into the issue.

The way out for a complex task is not forcing it but splitting it: after `agentintern task pull` locally, write the
subtasks into plan.md (`### Title` + `#### Acceptance criteria` + `#### Scope`), then run `agentintern task dispatch`.

## Language

Run `agentintern language` (default `en`) and write everything a human reads in that language: the PR description,
issue comments, and free-text report fields such as `stuck_at`, `needs`, `note` and `anomalies`. Keep the machine
contract in English: JSON keys, enum values (`pass`, `blocked`, `high`, premise categories), markers, labels and
branch names. Acceptance criteria are copied verbatim from the issue, never translated.
