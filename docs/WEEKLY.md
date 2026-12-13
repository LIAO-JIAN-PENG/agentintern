# Weekly notes

**English** | [繁體中文](zh-tw/WEEKLY.md)

Key points of each `agentintern weekly` report, kept by hand as evidence of whether the intern model works
([DOGFOODING.md](DOGFOODING.md), rule 5). Newest week first. Every hole becomes an infrastructure issue within a week,
or gets a note on why it won't be fixed (rule 4).

## 2026-W50: first end-to-end remote runs

```
Stage         S3 → target S4 (missing: permission)
This period   dispatched 4 | accepted 3 | rework 1 | blocked 0 | in progress 0
First pass    67%
Blocked rate  0%
Lead time     median 13.0 h
Touches       avg — / task
Review wait   median — h
Takeover time avg — min / task
```

Read with care: "dispatched 4" includes #16, which classify rejected (hole 4), so the real count is 3. Lead time runs
from issue creation to close and includes an overnight wait for review. Touches, review wait and takeover time were not computed yet (roadmap
v0.2).

### Setup this week

- The remote agent authenticates with a Claude Pro subscription token (`CLAUDE_CODE_OAUTH_TOKEN`) and is pinned to
  `claude-sonnet-5-5` (#11, PR #12).
- The Claude GitHub App had to be installed on the repo before `claude-code-action` could run.
- `scripts/seed-issues.sh` opened the four v0.2 seed issues (#13–#16).

### What worked

- **First full loop.** #13 → PR #17: classify, implement, verify report, CI and report gate, human accept.
- **Classify refused a vague spec.** #16 ("as nice as the GitHub version") was rejected with a suggested rewrite, as the
  seed intended.
- **Rework closed without a human.** `review rework 14` put `agent-ready` back; the agent pushed the fix to the same
  PR (#19) and CI passed again, about a minute later.
- **The deny policy held.** Resolving the #17 conflict by rebase needed a force push; the PreToolUse hook denied it.
  Merging `main` into the branch resolved it without rewriting history.

### Holes found

| # | Hole | Evidence | Premise | Fix |
|---|---|---|---|---|
| 1 | An infrastructure failure before the agent starts leaves the task in `agent:in-progress` with no report, and the metrics show 0% blocked | #14, #15: the Claude Code step failed because the GitHub App was not installed | feedback | `agent.yml`: an `if: failure()` step that labels `agent:blocked` + `blocked:environment` |
| 2 | Re-delivering after a rework leaves `agent:rework` on the issue; the metrics then count that rework twice (marker comment + label) | #14 had `agent:review` and `agent:rework` together until accept | feedback | `workflow.post_report` also removes the `rejected` label |
| 3 | The classify comment is posted again on every run | #13 has the same classification three times | feedback | update the existing classify comment by its marker instead of adding one |
| 4 | Metrics count a task rejected by classify as dispatched | #16 counted in "dispatched 4" | feedback | `metrics._is_agent_task` ignores tasks whose only marker is a complex classification |
| 5 | No v0.2 milestone, so the seed issues have none | milestones API returns an empty list | requirement | create the `v0.2` milestone and assign #16 and #20 |

### Next week

- File holes 1–4 as issues; 1 touches `.github/workflows/**` and needs human review.
- Rewrite #16's acceptance criteria and classify it again.
- Watch whether a Pro subscription is enough for more than one agent run a day.
