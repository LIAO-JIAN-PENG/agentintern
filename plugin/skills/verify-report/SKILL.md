---
name: verify-report
description: When a task is finished, produce a verify report — the result and evidence for every acceptance criterion, regression tests, anomalies, change size, risk. Use before opening a PR.
---

# Verify report

Humans decide only from evidence, so the report must let them choose "accept / rework / take over" within five minutes.

Write `.agentintern/out/verify.json`:

```json
{
  "kind": "verify",
  "task": "#12",
  "pr": 31,
  "review_url": "(fill in when there is a test environment)",
  "criteria": [
    {"text": "the acceptance criterion verbatim from the issue", "status": "pass", "evidence": ["tests/test_x.py::test_y", "artifacts/shot.png"]},
    {"text": "...", "status": "fail", "note": "why it failed and the observed behavior", "evidence": ["artifacts/err.log"]}
  ],
  "regression": {"passed": 42, "total": 42},
  "anomalies": ["error logs seen during tests that are unrelated to acceptance"],
  "change": {"files": 3, "additions": 80, "deletions": 4, "sensitive_paths": []},
  "risk": "low"
}
```

## Rules

- `criteria` map one-to-one to the issue's acceptance criteria, **copied verbatim**; never add, drop or reword them.
- `pass` always needs evidence (test name, screenshot, log excerpt path).
- `evidence` is always a list. `report validate` fails when a `*.py::name` or `tests/….py` in it does not exist; it does not run the test or check other text.
- `fail` / `skip` always need a note. Never hide failures; putting them first is fine.
- Compute `change` with `git diff --stat origin/main...HEAD`; check `sensitive_paths` against `risk.high_paths` in `.agentintern/config.toml`.
- Risk: touches a sensitive path → high; more than 5 files → medium; otherwise → low.
- Embed the same JSON in the PR description (the CI report gate checks it):

  ````
  ```json verify-report
  { ... }
  ```
  ````
- The PR description must also contain `Closes #<issue>` (`Fixes` / `Resolves` work too); the report gate fails without it, and the issue would not close on merge.
- When done: `agentintern report validate` → open the PR → `agentintern report post .agentintern/out/verify.json`.

## Language

Run `agentintern language` (default `en`) and write everything a human reads in that language: the PR description,
issue comments, and free-text report fields such as `stuck_at`, `needs`, `note` and `anomalies`. Keep the machine
contract in English: JSON keys, enum values (`pass`, `blocked`, `high`, premise categories), markers, labels and
branch names. Acceptance criteria are copied verbatim from the issue, never translated.
