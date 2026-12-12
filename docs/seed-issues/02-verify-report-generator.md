title: report draft: generate a verify report draft automatically
---
### Goal
Agents get change/regression wrong when writing them by hand. Add `agentintern report draft --task N` to fill computable fields from git and test results.

### Acceptance criteria
- Running `agentintern report draft --task 12 --base origin/main` prints valid verify JSON (criteria come from the issue's acceptance criteria with status skip and note "to be verified")
- `change.files`, `additions` and `deletions` equal the totals of `git diff --numstat`
- When a changed path matches `risk.high_paths`, `change.sensitive_paths` lists it and `risk` is "high"
- With `--junit <file>`, `regression.passed/total` equal the JUnit XML counts

### Scope
- src/agentintern/reports.py
- src/agentintern/cli.py
- tests/test_reports.py
