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
  11 cases; recording results and requiring them moved to v0.4, #151)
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

#151 moved to v0.4 (maintainer decision, 2026-12-22): until it lands, evals are run by hand and the result is written
in the PR, so v0.2 does not wait for the required check.

## v0.3 — enterprise platforms
- ADO adapter (REST + service principal; work item = PBI; state fields mapped to the label state machine)
- GitLab adapter (glab CLI)
- Air-gapped mode: model gateway configuration, offline install bundle

## v0.4 — autonomy raised or lowered by data
- L0–L3 per task type (release drafts, sanity checks, bug fixes, …)
- Stable first-pass rate and post-release defects → suggest raising automatically; incidents → lower automatically
- Static dashboard (Pages): per-repo stage, blocked-category trends
- #151: eval results are recorded and required before a skill, prompt or model change (moved from v0.2)

## v0.5 — autonomous remote runtime
- Agent SDK runner (self-hosted runner / k8s Job) replacing the action, for air-gapped networks
- Review apps: kind/k3d + Helm, one test environment per agent PR, E2E (Playwright) evidence flows into reports
- Data-masking tool layer (rules live in the tools, not the prompt)

## v1.0 — scale
- Parallel agents (worktree pool, concurrency control, cost budget)
- Multi-repo workspace (repos.yaml, cross-repo specs)
- Policy as code (policy files take effect only after review, with regression tests)
