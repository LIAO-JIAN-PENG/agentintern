# Dogfooding: building agentintern with agentintern

**English** | [繁體中文](DOGFOODING.zh-TW.md)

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

## Getting started (moving this repo from S3 to S4)

| Gap | Action | Definition of done |
|---|---|---|
| Permission: dedicated agent identity | Create a GitHub App (write on contents/issues/PRs), store its token as `AGENTINTERN_BOT_TOKEN`, set `alm.agent_login` | `agentintern audit` shows perm.identity ✅; agent PRs are authored by the bot |
| Model | Set the `ANTHROPIC_API_KEY` secret | agent.yml completes one routine issue |
| Labels | `agentintern labels sync` | all state labels exist |
| Seed issues | `scripts/seed-issues.sh` | the roadmap v0.2 issues are on GitHub and have been classified |

## Signals to watch

- **Blocked rate by category**: which premise blocks the agent most often? That is the next infrastructure to build.
- **First-pass rate**: the quality of specs and skills.
- **Local takeover ratio**: how many tasks end up pulled by a human? What share of subtasks is routine after splitting?
- **Times the agent touched the "do not touch" list**: should be 0; anything else means a hole in the policy or
  CLAUDE.md.
