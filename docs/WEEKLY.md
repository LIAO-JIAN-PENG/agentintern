# Weekly notes

**English** | [繁體中文](zh-tw/WEEKLY.md)

Key points of each `agentintern weekly` report, kept by hand as evidence of whether the intern model works
([DOGFOODING.md](DOGFOODING.md), rule 5). Newest week first. Every hole becomes an infrastructure issue within a week,
or gets a note on why it won't be fixed (rule 4).

## 2026-W53: the first run in another repo, and a week that mostly waited for merges

Taken on 2027-01-02, a Saturday, so the week is not over; Sunday counts toward the next entry.

```
Stage         S5 → target S4 (missing: —)

This period   dispatched 0 | accepted 0 | rework 0 | blocked 0 | in progress 0
First pass    —
By model      —
By type       —
After accept  0 of 66 accepted tasks had a defect (observed for 14 days; across the 106 issues read, not only this period)
Blocked rate  —
Lead time     median — h
Touches       avg — / task
Review wait   median — h
Takeover time avg — min / task
Cost/accepted —
Blocked by    —
Stuck         —
Untrusted     0 records ignored
```

Read with care: this period's numbers are empty because this repo dispatched nothing to the remote agent. Local agents did
the work, and the report does not see them (hole 1 of W52, still open).
Counted by hand from 2026-12-28 to 2027-01-02 01:00 (UTC+8): 12 PRs merged, 6 of them from `agent/*` branches, and 6 issues
completed (#206, #209, #210, #221, #225, #227). 9 of the 12 PRs were merged on 2027-01-01. The stage is S3 with
`audit --evidence`.

### Direction

- **Installing into another repo works end to end once.** The workflow templates and the installation guide are complete
  (#206–#210). On a private throwaway repo the remote agent ran 5 times: 3 tasks and 2 reworks. Every run ended in a PR with
  green CI. The agent and the verifier together cost about $0.8 for these runs. Three small tasks on one repo say nothing
  about a pass rate.
- **The verifier stays advice only, and it got worse at finding defects.** It found 10 of 11 known defects in its first exam
  and 6 of 11 in its second retake, where at least 8 were needed; it also missed all 3 new ones. The maintainer released
  the new version anyway, as advice (#211).
- **The local operator session looks for work itself.** It may now give idle local agents work that is reversible, stays on
  the machine and costs no money. Merging, opening issues, permissions and spending stay with the maintainer.

### What worked

- **Writing the installation guide and trying it found three errors in the product, all fixed this week**: `audit` misread
  CI workflows (#221), the verifier ignored the project's language (#225), and a task that adds a dependency was classified as low risk (#227).
- **Rework stays on the same PR.** Both reworks on the trial repo reused the open PR, also when the reason did not name it.
- **A PR without a report is not reviewed.** Adding the report to the description started one review, and a later edit did
  not start another. That trial PR was opened by hand; a remote agent that forgets its report was not tried.
- **Work continues by itself after a quota reset.** It did so twice, on 2026-12-28 and 2027-01-01. The quota watch
  itself was wrong for about 3 days: it kept showing 41% of the weekly quota while the real figure reached 99%. The
  scheduled checks now read live usage; the watch itself is not fixed yet.

### Holes found

| # | Hole | Evidence | Premise | Fix |
|---|---|---|---|---|
| 1 | Work stops while a PR waits for the maintainer | #217 was ready for 76.8 hours before its merge, and the local agents had nothing to do in that time; #211 waited 11.1 hours and #218 11.6 | feedback | no issue: the operating routine changed on 2027-01-01 to do independent work meanwhile; one day is too short to judge it |
| 2 | Many small approvals | the maintainer answered about 18 times on 2027-01-01, several times for a trial step that cost less than $0.20 | permission | no issue: a habit, not a product gap; approve one budget for a batch of trial tasks |
| 3 | Nothing warned about a new dependency | on the trial repo, classification, the agent's report and the verifier all let it pass without a remark | permission | partly fixed by #227: classification (when the Scope lists the lockfile) and the report now say high risk; the verifier is unchanged. Projects that are already installed must add their lockfile to `high_paths` themselves |
| 4 | The verifier finds fewer defects than in its first exam | 10 of 11, then 6 of 11, and 0 of 3 new ones; going back to the first instructions did not help on 4 of the missed tasks, and a try with a stronger model stopped at its spending limit without a conclusion (#211) | verification | no issue yet: the cause is unknown and another exam costs money; until then its opinion blocks nothing and a person decides every merge |

### Next

- Revoke the token of the trial repo and check that it stops working.
- Prepare the first external repo (#154).
- Still open from W52: whether local work goes through dispatch and accept, the 7 missing answers to the verifier, and
  whether stop 2 of the roadmap is reached.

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
