# Dogfooding: building agentintern with agentintern

**English** | [繁體中文](zh-tw/DOGFOODING.md)

The goal is not a demo but **proof that the intern model works**: every new feature in this repo goes through the process it
defines, and reports results with its own metrics. If agentintern cannot make its own development faster and more
trustworthy, it should not be pushed onto anyone else.

## Rules

1. Every new feature starts as an issue (`.github/ISSUE_TEMPLATE/agent-task.yml`, acceptance criteria required).
2. Run `agentintern classify` first: routine → label `agent-ready` for the remote agent; complex → `task pull` and split
   it locally. With `[dispatch] auto_risk` set (e.g. `["low"]`), `ops.yml` does the labeling itself: every two hours
   and whenever an issue closes it runs `agentintern auto-dispatch`, which re-classifies untouched open issues and sends
   routine ones, opened by the owner, a member or a collaborator, within the allowed risk to the agent until WIP reaches `wip_limit`. Review and merge stay human.
3. Agents may not just say "I can't": without a report, the Stop hook blocks and the CI report gate blocks.
4. Each blocked-report category becomes an infrastructure issue within a week (or a note on why it won't be fixed).
5. Every Monday `ops.yml` produces the weekly report; key points are kept by hand in `docs/WEEKLY.md` as evidence of
   whether the method works.
6. CI gate: `agentintern audit --min-stage S2`. After moving up a stage, raise `min_stage` — it only goes up.

## Planning

The roadmap decides what gets built; a PR is the smallest unit that closes one issue, not a unit of effort.

1. **One milestone per roadmap version** (`v0.2`, `v0.3`, …). An issue is started only when it belongs to the current
   milestone. An idea outside the roadmap gets the `icebox` label and is reviewed once a week: promoted to a
   milestone, or closed with a reason. A hole found on the way does not join the current milestone by default: it joins
   only if it makes a feature of this version give a wrong result, or stops the agent from delivering, and it is then
   added to the version's exit criteria in the roadmap. Any other hole goes to the next milestone or gets `icebox`.
2. **WIP limit.** At most `[dispatch] wip_limit` issues (`.agentintern/config.toml`) are `agent:in-progress` or
   `agent:human-takeover` at once. Finish or block one before starting the next.
3. **One issue, one PR, always based on `main`.** No stacked PRs: if B needs A, open B after A merges. A fix found on
   the way (a CI permission, a typo) goes into the PR you are working on, not a PR of its own.
4. **Size.** Aim for under ~400 changed lines excluding tests and zh-TW copies. A task that will clearly be larger is
   split into subtasks with `agentintern task pull` + `dispatch` before any code is written.
5. **Branch name:** `agent/<issue>-<slug>`, e.g. `agent/12-audit-evidence`; the slug is 2–5 lowercase words from the
   issue title. `agentintern task pull` creates it, and reuses one that already exists for the issue.
6. **Decisions.** Record a design decision in the PR's `## Decision` section; write an ADR only when it passes the
   bar in [docs/adr/README.md](adr/README.md).
7. **Red is never normal.** A failing workflow on `main` is fixed or disabled within a day, not left running.
8. **Release.** When every issue in the version's exit criteria ([ROADMAP.md](ROADMAP.md)) is closed: set
   `__version__` in `src/agentintern/__init__.py` (the only place the version lives), tag the merge commit on `main` as
   `vX.Y.0`, publish a GitHub Release whose notes list the milestone's closed issues, then close the milestone. No
   release branches: cut `release/X.Y` from the tag only when an old version needs a fix.

## Next step: from S3 to S4

The model token (`CLAUDE_CODE_OAUTH_TOKEN` secret, from `claude setup-token`), the state labels, the `v0.2`
milestone and the agent identity (`alm.agent_login = "claude[bot]"`) are set up. What is left:

| Gap | Action | Definition of done |
|---|---|---|
| Feedback: CI failures routed back | Let `feedback.yml` restart the agent on a real CI failure | `agentintern audit --evidence` shows feedback.ci ✅: a `ci-retry` followed by a verify report |
| Feedback: stuck-task detection | GitHub delays the 2-hourly `ops` schedule by many hours (8–21h between runs, 2026-12-13 to 12-16); make it run reliably | `agentintern audit --evidence` stays ✅ for feedback.stuck all day: last scheduled success within `[stuck] evidence_max_hours` |

## Signals to watch

- **Blocked rate by category**: which premise blocks the agent most often? That is the next infrastructure to build.
- **First-pass rate**: the quality of specs and skills.
- **Local takeover ratio**: how many tasks end up pulled by a human? What share of subtasks is routine after splitting?
- **Times the agent touched the "do not touch" list**: should be 0; anything else means a hole in the policy or
  CLAUDE.md.
