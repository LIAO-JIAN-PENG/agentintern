title: audit --evidence: check that workflows actually succeeded
---
### Goal
The audit only checks whether config files exist. Add `--evidence`, which uses gh to look up recent workflow runs, so S3/S4 ratings need real evidence.

### Acceptance criteria
- Running `agentintern audit --evidence --json` makes the `verify.ci` evidence field contain the conclusion and run URL of the latest ci workflow run
- When the last 5 ci runs all failed, `verify.ci` status is warn
- Without `--evidence` the output is exactly the same as today (all existing tests pass)
- New gh calls are replaced by a fake runner in tests; `pytest -q` needs no network

### Scope
- src/agentintern/audit.py
- src/agentintern/cli.py
- tests/test_audit.py
