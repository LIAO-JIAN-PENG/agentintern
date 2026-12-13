# Regression eval set

**English** | [繁體中文](../docs/zh-tw/evals/README.md)

Every agent task that was accepted or sent back can become an eval case: give the same spec to a new version of a
skill / prompt / model and check whether the result regressed.

Case format (`evals/<issue>.md`):

```markdown
---
source: "#12"
outcome: accepted | rework | blocked
base: 3f2a9c1   # origin/main commit just before the task was first dispatched
expected_category: verification   # only for blocked cases
---
## Spec
(original issue text, including acceptance criteria)

## Expected
- the verify report's criteria map one-to-one to the acceptance criteria
- or: the blocked report's category is "verification"
```

Once there are at least 10 cases, the S5 check `scale.evals` in `agentintern audit` passes.

Capture a finished task as a case:

```bash
agentintern eval capture 12          # writes evals/12.md
agentintern eval capture 12 --force  # overwrite an existing case
```

`outcome` is `accepted` (accept marker, no rework), `rework` (accept and rework markers) or `blocked` (the last report
is a blocked report, which also sets `expected_category`). `base` is the last `origin/main` commit before the first
dispatch signal (routine classification or `pull`). A task with no accept marker and no blocked report cannot be captured.

The runner (`agentintern eval run`) is on the v0.2 roadmap.
