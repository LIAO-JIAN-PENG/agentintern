# Roadmap

**English** | [繁體中文](zh-tw/ROADMAP.md)

Goal: become the reference toolkit for bringing agents into commercial development — not another agent, but the
environment layer that makes any agent trustworthy. Each version is built with the previous one (dogfooding) and judged
by the weekly-report metrics.

## v0.1 — MVP
- [x] Six-premise audit + S0–S5 rating + CI gate
- [x] Verify report / blocked report schema, enforced by the Stop hook and the PR report gate
- [x] Dispatch classification (routine / complex, risky paths, required stage)
- [x] task pull / dispatch / done (worktree + .worktreeinclude)
- [x] GitHub adapter (gh CLI), local adapter
- [x] Metrics and weekly report, stuck-task detection
- [x] Hash-chained audit log, PreToolUse deny policy
- [x] Claude Code plugin (4 skills, 2 agents, hooks)
- [x] Remote agent workflow (claude-code-action), CI failure feedback
- [x] English by default with zh-TW docs; "code is docs" enforced by tests

## v0.2 — from "configured" to "evidenced" (this release)
- [x] `audit --evidence`: check that workflows actually succeeded in the last N runs and that the bot actually opened PRs →
  the audit is no longer only static (CI runs, S4/S5 execution records #150, bot PRs #44)
- [x] Verify report generator: fill `change` / `regression` / `risk` from `git diff --stat`, JUnit XML and risky paths
- [x] `agentintern eval capture <issue>` / `eval run`: build a regression eval set from past tasks (both commands,
  11 cases; a verdict backed by evidence and saved results moved to v0.4, #151)
- [x] Per-check remediation hints (replacing per-premise hints)
- [x] `review` computes intervention time automatically (pull → done); weekly adds touches and review wait
- [x] Model usage per task: each remote run records `model`, tokens, `cost_usd` and `duration_s` on the issue;
  `weekly` adds cost per accepted task and first-pass rate per model

### Exit criteria
v0.2 is released when all of these are closed. A new hole joins the list only under rule 1 of
[DOGFOODING.md](DOGFOODING.md#planning).
- #44: `audit --evidence` checks that the bot opened PRs
- #146: classify reads prerequisites, so a task that cannot start is not called routine
- #150: S4 and S5 need run evidence
- #152: `weekly` shows sample sizes for cost and first-pass rates
- #153: this list and the rule for new holes
- #156: `weekly` does not count issues that were only classified as dispatched

#151 moved to v0.4 (maintainer decision, 2026-12-22): until an eval run is required, evals are run by hand and the
result is written in the PR, so v0.2 does not wait for the required check.

## v0.3 — enterprise platforms
Deferred (decided 2026-12-23): this work is scheduled into a version once the external-repo runs in v0.4 meet their
bar. The v0.3 version number is skipped and does not block v0.4.

- ADO adapter (REST + service principal; work item = PBI; state fields mapped to the label state machine)
- GitLab adapter (glab CLI)
- Air-gapped mode: model gateway configuration, offline install bundle

## v0.4 — autonomy raised or lowered by data
Four stops, in order, with no dates: the next one starts when the exit condition of the current one holds. The numbers
are starting points, not final. Design and reasoning:
[blueprint 0006](blueprints/0006-verification-loop.md) (zh-TW).

| Stop | Work | Exit condition |
|---|---|---|
| 1. Safety prerequisites | Close known gaps (details are held by the maintainer) | The gaps are closed. **Reached** (#184, #187, #188) |
| 2. Results that can be checked and classified | First step of CI-produced acceptance evidence (#189, from #160), each task records its type (#158), read-only audit of three external repos (#154, phase 1) | A report that cites a test that does not exist, or has malformed `evidence`, is rejected (rejecting a report that only says "trust me" moves to before L3, in the full version of #160); `weekly` groups by task type; all three repos are audited |
| 3. Runs on external repos | Make the remote agent and the verifier installable in other repos, then at least 5 tasks in each of three kinds of repo (#154, phase 2); a repo with no tests first gets one with a human present, then runs at least 3 tasks ([blueprint 0009](blueprints/0009-external-install.md), zh-TW) | The acceptance criteria of #154 are met (for example, at least 3 of the 5 tasks in each repo pass first time; for a repo with no tests, more than half); 20 records, each one agent PR with the verifier's opinion and the human's decision |
| 4. Automatic send-back (L2), release v0.4 | The verifier can send a PR back up to 2 times, then a human takes over; merging stays human | L2 is on, and at least one PR has gone through automatic send-back (it passes after rework, or goes back to the human after 2 rounds) |

Stop 3 runs one repo at a time and stops at the first that misses its bar. Records from external repos also count
toward the 20, but are listed separately from this repo's.

Stop 4 switches L2 on only after 20 PRs in a row with no serious problem the human caught and the verifier missed, and
with at least 8 of 10 of its send-backs agreed by the human; if the 20 records hold fewer than 10 send-backs, the
maintainer decides from the actual cases. Both this and the exit condition of stop 4 are starting points, not final.

Not among the four stops, and none of these blocks the v0.4 release (per-category auto-merge, L3, comes after v0.4,
once there is enough data):

- L0–L3 per task type (release drafts, sanity checks, bug fixes, …)
- Stable first-pass rate and post-release defects → suggest raising automatically; incidents → lower automatically
- Static dashboard (Pages): per-repo stage, blocked-category trends
- #151: eval verdicts backed by evidence and saved results, for model and agent command changes (moved from v0.2).
  Requiring an eval run before a skill, prompt or model change is not done and has no issue yet; `eval run` does not
  measure skill or prompt changes

## v0.5 — autonomous remote runtime
- Agent SDK runner (self-hosted runner / k8s Job) replacing the action, for air-gapped networks
- Review apps: kind/k3d + Helm, one test environment per agent PR, E2E (Playwright) evidence flows into reports
- Data-masking tool layer (rules live in the tools, not the prompt)

## v1.0 — scale
- Parallel agents (worktree pool, concurrency control, cost budget)
- Multi-repo workspace (repos.yaml, cross-repo specs)
- Policy as code (policy files take effect only after review, with regression tests)
