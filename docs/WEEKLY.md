# Weekly notes

**English** | [繁體中文](zh-tw/WEEKLY.md)

Key points of each `agentintern weekly` report, kept by hand as evidence of whether the intern model works
([DOGFOODING.md](DOGFOODING.md), rule 5). Newest week first. Every hole becomes an infrastructure issue within a week,
or gets a note on why it won't be fixed (rule 4).

## 2026-W52: an independent verifier, and a report that missed the week's work

Taken on 2026-12-27, the last day of the week.

```
Stage         S5 → target S4 (missing: —)

This period   dispatched 1 | accepted 1 | rework 0 | blocked 0 | in progress 0
First pass    100% (1 / 1)
By model      claude-sonnet-5-5 100% (1 / 1)
By type       unknown 100% (1 / 1)
After accept  0 of 29 accepted tasks had a defect (observed for 14 days; across the 103 issues read, not only this period)
Blocked rate  0%
Lead time     median 114.1 h
Touches       avg 1.0 / task
Review wait   median 107.8 h
Takeover time avg — min / task
Cost/accepted $0.1469 (1 / 1 accepted tasks with usage)
Blocked by    —
Stuck         —
Untrusted     0 records ignored
```

Read with care: the one task is #156. The other issues finished this week were done by agents on the maintainer's machine
and never went through dispatch and accept, so the report does not see them (hole 1). Counted by hand from
2026-12-21 to 2026-12-27 (UTC+8): 26 PRs merged, 15 of them from `agent/*` branches, and 15 issues completed. Lead time and
review wait also come from #156 alone, and most of that is waiting for a human review; one task says nothing about
reviews in general. The stage is S3 with `audit --evidence`; S5 rests on configuration alone (hole 3).

### Direction

- **Independent verification comes first.** The verifier passed its exam and now leaves an advisory opinion on agent PRs
  (#168, [0006](blueprints/0006-verification-loop.md)).
- **Records before automation.** Records count by who wrote them (#188), a report that names a missing test is rejected
  (#191), and defects after accept and task types are recorded (#185, #199).
- **Four stops lead to v0.4**, with the external-repo runs before automatic rework ([ROADMAP.md](ROADMAP.md)). v0.2.0 was
  released on 2026-12-22.
- **Installing into other repos is designed** ([0009](blueprints/0009-external-install.md)) and split into #206–#210.

### What worked

- **The read-only pilot found real errors in the product.** 10 of 45 audit results on three external repos were wrong
  ([PILOT.md](PILOT.md)); tests kept next to the source are now found (#198).
- **Asking before leaving the Scope.** While working on #208 the agent found that the fix needed a file outside the
  issue's Scope and asked first; the issue was updated before the code.

### Holes found

| # | Hole | Evidence | Premise | Fix |
|---|---|---|---|---|
| 1 | Work done by local agents is missing from `weekly` | none of the 15 completed issues is counted (#156 closed on 2026-12-20 and is not one of them); 8 of them carry `agent:hold`, the other 7 no label at all, and none has a dispatch or accept label | feedback | no issue yet: decide first whether local work should go through dispatch and accept |
| 2 | The maintainer's answer to the verifier's opinions is not kept up to date | 12 merged PRs have an opinion, 5 answers are logged; automatic rework needs 20 | feedback | no issue: a habit, not a product gap; log the missing 7 by hand |
| 3 | `weekly` shows the stage from configuration only | S5 in the report, S3 with `audit --evidence` | verification | no issue: #150 already added `--evidence`, which gives the real stage; read that one |

### Next

- Finish #206–#210, then try the installation on a throwaway repo before the first external one.
- Decide whether local work goes through dispatch and accept, then open an issue for hole 1 or note why not.
- Log the 7 missing answers.
- Check whether stop 2 of the roadmap is reached.

## 2026-W51: auto-dispatch, and numbers that look better than they are

Taken on 2026-12-15, so the week is not over. The report covers the last 7 days and therefore includes the end of W50.

```
Stage         S3 → target S4 (missing: permission)

This period   dispatched 69 | accepted 62 | rework 10 | blocked 3 | in progress 1
First pass    81%
By model      claude-sonnet-5-5 100%
Blocked rate  4%
Lead time     median 0.4 h
Touches       avg 1.3 / task
Review wait   median 0.1 h
Takeover time avg 7.2 min / task
Cost/accepted $0.0999
Blocked by    environment 3
Stuck         —
```

Read with care: "dispatched 69" includes issues that were only classified (hole 4). Cost and the per-model rate come
from one task, #145 (hole 3).

### What worked

- **Most merged PRs come from the agent.** 38 of the 71 PRs merged so far were opened by `app/claude`.
- **Auto-dispatch runs low-risk tasks without a human.** #145 was dispatched, delivered and had its usage recorded
  within two minutes.
- **Review catches what tests miss.** #62 was sent back because a test could start the real `claude`; #69 because scope
  parsing misread real cases.
- **Missing reports are visible.** The three blocked tasks (#52, #83, #95) were all runs that ended without a report, and
  all three were accepted later.

### Holes found

| # | Hole | Evidence | Premise | Fix |
|---|---|---|---|---|
| 1 | The stage can rise on configuration alone | setting `alm.agent_login` in a copy of the repo moves the audit from S3 to S5 | verification | #150 |
| 2 | Nothing requires an eval run before a prompt or skill change | one recorded case out of 11; PRs #100, #135 and #142 changed the agent setup without one | verification | #151 |
| 3 | `weekly` shows rates without sample sizes | cost and per-model rate rest on 1 of 62 accepted tasks | feedback | #152 |
| 4 | An issue that was only classified counts as dispatched | #150 and #151 are on hold, yet the count includes them | feedback | #156 |
| 5 | The milestone has no end | 33 of 57 issues in v0.2 were holes found on the way | requirement | #153 |
| 6 | CI failures never restarted the agent | PR #121 was fixed by hand | feedback | #125, merged; no live retry seen yet |
| 7 | Classify ignores prerequisites | #44 was called routine while it waits for a bot identity | requirement | #146 |
| 8 | The claim guard blocks a teammate session that holds the claim | merging PR #144 | permission | #147 |

### Next

- Close the v0.2 exit criteria in [ROADMAP.md](ROADMAP.md).
- Watch for the first live CI retry.
- Scheduled `ops` runs are far apart: 5 in about two days, against one every two hours in `ops.yml`. #150 checks this.

## 2026-W50: first end-to-end remote runs

```
Stage         S3 → target S4 (missing: permission)
This period   dispatched 4 | accepted 3 | rework 1 | blocked 0 | in progress 0
First pass    67%
Blocked rate  0%
Lead time     median 13.0 h
Intervention  avg — min / task
```

Read with care: "dispatched 4" includes #16, which classify rejected (hole 4), so the real count is 3. Lead time runs
from issue creation to close and includes an overnight wait for review. Intervention time is not computed yet (roadmap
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
