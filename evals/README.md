# Regression eval set

**English** | [繁體中文](../docs/zh-tw/evals/README.md)

Every agent task that was accepted or sent back can become an eval case: give the same spec to a new version of a
skill / prompt / model and check whether the result regressed.

Case format (`evals/<issue>.md`):

```markdown
---
source: "#12"
outcome: accepted | rework | blocked
expected_category: verification   # only for blocked cases
---
## Spec
(original issue text, including acceptance criteria)

## Expected
- the verify report's criteria map one-to-one to the acceptance criteria
- or: the blocked report's category is "verification"
```

Once there are at least 10 cases, the S5 check `scale.evals` in `agentintern audit` passes.
The runner (`agentintern eval run`) is on the v0.2 roadmap.
