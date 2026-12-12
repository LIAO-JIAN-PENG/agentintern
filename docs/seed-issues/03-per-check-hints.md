title: Per-check remediation hints in the gap list
---
### Goal
The gap list uses premise-level hints, so e.g. the regression eval gap shows a deployment hint. Give every check its own remediation hint.

### Acceptance criteria
- Every item in `audit.CHECKS` has a non-empty hint string (checked by a test)
- In the gap list printed by `agentintern audit`, the `scale.evals` row contains "evals/"
- Every check object in `agentintern audit --json` contains a `hint` field

### Scope
- src/agentintern/audit.py
- tests/test_audit.py
