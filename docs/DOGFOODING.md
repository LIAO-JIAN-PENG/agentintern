# Dogfooding: building agentintern with agentintern

**English** | [繁體中文](zh-tw/DOGFOODING.md)

The goal is not a demo but **proof that the intern model works**: every new feature in this repo goes through the process it
defines, and reports results with its own metrics. If agentintern cannot make its own development faster and more
trustworthy, it should not be pushed onto anyone else.

## Rules

1. Every new feature starts as an issue (`.github/ISSUE_TEMPLATE/agent-task.yml`, acceptance criteria required).
2. Run `agentintern classify` first: routine → label `agent-ready` for the remote agent; complex → `task pull` and split
   it locally.
3. Agents may not just say "I can't": without a report, the Stop hook blocks and the CI report gate blocks.
4. Each blocked-report category becomes an infrastructure issue within a week (or a note on why it won't be fixed).
5. Every Monday `ops.yml` produces the weekly report; key points are kept by hand in `docs/WEEKLY.md` as evidence of
   whether the method works.
6. CI gate: `agentintern audit --min-stage S2`. After moving up a stage, raise `min_stage` — it only goes up.

## Planning

The roadmap decides what gets built; a PR is the smallest unit that closes one issue, not a unit of effort.

1. **One milestone per roadmap version** (`v0.2`, `v0.3`, …). An issue is started only when it belongs to the current
   milestone. An idea outside the roadmap gets the `icebox` label and is reviewed once a week: promoted to a
   milestone, or closed with a reason.
2. **WIP limit: two.** At most two issues are `agent:in-progress` or `agent:human-takeover` at once. Finish or block
   one before starting the next.
3. **One issue, one PR, always based on `main`.** No stacked PRs: if B needs A, open B after A merges. A fix found on
   the way (a CI permission, a typo) goes into the PR you are working on, not a PR of its own.
4. **Size.** Aim for under ~400 changed lines excluding tests and zh-TW copies. A task that will clearly be larger is
   split into subtasks with `agentintern task pull` + `dispatch` before any code is written.
5. **Branch name:** `agent/<issue>-<slug>`, e.g. `agent/12-audit-evidence`; the slug is 2–5 lowercase words from the
   issue title. `agentintern task pull` creates it, and reuses one that already exists for the issue.
6. **Decisions.** Record a design decision in the PR's `## Decision` section; write an ADR only when it passes the
   bar in [docs/adr/README.md](adr/README.md).
7. **Red is never normal.** A failing workflow on `main` is fixed or disabled within a day, not left running.

## Getting started (moving this repo from S3 to S4)

| Gap | Action | Definition of done |
|---|---|---|
| Permission: dedicated agent identity | Create a GitHub App (write on contents/issues/PRs), store its token as `AGENTINTERN_BOT_TOKEN`, set `alm.agent_login` | `agentintern audit` shows perm.identity ✅; agent PRs are authored by the bot |
| Model | Run `claude setup-token` with a Claude Pro/Max subscription and store the token as the `CLAUDE_CODE_OAUTH_TOKEN` secret (usage counts against that person's subscription; for a shared or org setup, use a Console API key via `anthropic_api_key` instead) | agent.yml completes one routine issue |
| Labels | `agentintern labels sync` | all state labels exist |
| Milestone | Create the `v0.2` milestone and assign the seed issues to it | every open roadmap issue has a milestone |
| Seed issues | `scripts/seed-issues.sh` | the roadmap v0.2 issues are on GitHub and have been classified |

## Signals to watch

- **Blocked rate by category**: which premise blocks the agent most often? That is the next infrastructure to build.
- **First-pass rate**: the quality of specs and skills.
- **Local takeover ratio**: how many tasks end up pulled by a human? What share of subtasks is routine after splitting?
- **Times the agent touched the "do not touch" list**: should be 0; anything else means a hole in the policy or
  CLAUDE.md.
