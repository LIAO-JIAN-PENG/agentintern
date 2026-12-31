# agentintern

**English** | [繁體中文](docs/zh-tw/README.md)

[![ci](https://github.com/LIAO-JIAN-PENG/agentintern/actions/workflows/ci.yml/badge.svg)](https://github.com/LIAO-JIAN-PENG/agentintern/actions/workflows/ci.yml)
[![release](https://img.shields.io/github/v/release/LIAO-JIAN-PENG/agentintern)](https://github.com/LIAO-JIAN-PENG/agentintern/releases)
[![license](https://img.shields.io/github/license/LIAO-JIAN-PENG/agentintern)](LICENSE)
![python](https://img.shields.io/badge/python-3.11%2B-blue)
![zero dependencies](https://img.shields.io/badge/runtime%20dependencies-0-brightgreen)
![self-audit](https://img.shields.io/badge/self--audit-S3-blue)

**Onboard your coding agent like an intern: predictable tasks, reviewed work, earned autonomy.**

agentintern is not another agent. It is the environment layer around the agent you already use: it decides which tasks
are safe to hand over, makes the agent report in a fixed format, and measures whether the work was actually accepted.

![From issue to weekly report: classify, agent, report, gate, review, with rework and blocked branches](docs/assets/task-flow.en.png)

> "It's all about trust. Not blind trust, but investing in the agent's environment so you have a reason to believe
> it will do the right thing."
> — paraphrased from Lauren Tan (@poteto), talk *All Code Is Slop (Except Mine)*

## Why

After adopting an agent platform, most of what teams hit is not a tooling problem — the conditions the agent needs
are simply not in place yet:

| Symptom on the ground | Root cause | What agentintern does |
|---|---|---|
| The agent says "I can't" and nobody knows where it got stuck | No structured exit for failure | **Blocked report**: enforced by the Stop hook, one of six categories → infrastructure backlog |
| Development takes 2–5× longer | Tasks dispatched beyond what the repo supports | **Audit + classification**: dispatch only "routine" tasks that match the stage |
| Verification is still manual | Humans judge right and wrong | **Verify report**: evidence for every acceptance criterion, checked by a CI gate |
| KPIs measure usage | Input mistaken for output | **Metrics**: accepted, first-pass rate, blocked rate by category, intervention time |
| Complex tasks stall remotely | No path to take over locally | **task pull / dispatch / done**: human ⇄ agent handoff on the same branch |

## The intern model

You are the senior; the agent is your intern. agentintern turns the way good teams run an internship into tooling:

| A good internship | agentintern |
|---|---|
| The intern gets scoped, predictable tasks | `classify`: only "routine" tasks that match the repo's stage are dispatched |
| Stuck? Ask in a known format, don't go silent | **Blocked report**, enforced by the Stop hook |
| Hand in work with the test results attached | **Verify report**, checked by a CI gate |
| A senior reviews before anything ships | `review accept / rework`; risky paths always need human code review |
| The senior can take over at any moment | `task pull / dispatch / done` on the same branch |
| A weekly report | `weekly`: accepted, first-pass rate, blocked categories, intervention time |
| Good interns earn more responsibility | Stages S0–S5; autonomy is raised or lowered by the data |
| A safe desk: they cannot break production | Hooks: audit log + deny policy; narrowed tool permissions |

The CLI is `agentintern`, with `intern` as a short alias (`intern audit`, `intern task pull 12`).

## Core model

**What an agent can do = the intersection of six premises**: knowledge, environment, verification, permission,
feedback, requirement. The stage (S0–S5) is set by the **weakest premise** — if verification is still manual, you stay
at S2 no matter how good the platform is.

```
S0 chat → S1 reads → S2 builds & tests → S3 verifies → S4 closed loop → S5 scale
```

## Quick start

```bash
pip install -e ".[dev]"        # or scripts/dev-up.sh
scripts/kind-up.sh             # optional: local kind cluster, contexts agentintern-dev (writable) / agentintern-prod (read-only)
agentintern init                 # create config, CLAUDE.md, issue template, .worktreeinclude in your repo
agentintern audit                # audit: current stage, weakest premise, list of gaps
agentintern labels sync          # create agent-ready / agent:blocked / blocked:<category> labels on GitHub
agentintern classify 12          # pre-dispatch classification (exit 0 = routine, can be labeled agent-ready)
agentintern auto-dispatch --dry-run  # which routine issues [dispatch] auto_risk would send to the agent, and why others wait
```

## Installing in another repository

`pip install` in this clone is for working on agentintern itself. To use it on your project:

1. Install the CLI from one pinned commit, then `agentintern init` in your repository and fill in what it writes.
2. Give the repository a one-command environment, tests and CI: tasks are dispatched from stage S2.
3. Add the Claude GitHub App, a model token, permissions, hooks and labels.
4. Copy the three workflows from [`templates/workflows/`](templates/workflows/) (agent, independent verifier, report
   gate), fill in their values and describe to the verifier how to run your tests.
5. Make `report-gate` a required check; until then it only advises.

The [step-by-step guide](docs/MAINTAINER.md#installing-agentintern-in-another-repository) says what to see after each
step. A repository without tests starts [another way](docs/MAINTAINER.md#starting-a-repository-without-tests). Nothing on
GitHub and none of the templates has been run on another repository yet.

## Claude Code plugin

`plugin/` gives the agent its side of the process. Install the CLI first, either on `PATH` or in your project's `.venv`,
then load the plugin from a clone of this repo:

```bash
claude --plugin-dir /path/to/agentintern/plugin
```

| Part | What it does |
|---|---|
| Skills `readiness-audit`, `task-classify` | judge what the static rules cannot: repo readiness, whether a task is routine |
| Skills `verify-report`, `blocked-report` | write the report the agent has to deliver before stopping |
| Agents `verifier`, `reviewer` | check acceptance criteria with evidence; review a change before a human does |
| Hooks | audit log and deny policy before every tool call; report check on stop |

The hooks run the `agentintern` on `PATH`. Without one they run `.venv/bin/agentintern` from the first of these that has
it: the directory the session started in, the repository (or worktree) root, the main checkout of a git worktree. When
none has it, each hook shows a one-line notice and lets the work continue without logging or checking anything. This
repo's `.claude/settings.json` uses the same command.

## Commands

| Command | Purpose |
|---|---|
| `agentintern audit [--json] [--strict] [--evidence] [--min-stage S2]` | six-premise audit, CI gate |
| `agentintern classify <issue> [--comment --label]` | pre-dispatch classification |
| `agentintern report validate\|render\|post\|extract\|example` | verify report / blocked report |
| `agentintern report draft --task <n> [--base origin/main] [--junit <file>]` | prefill a verify report from the issue, `git diff --numstat` and JUnit XML (skipped, failed and errored tests count as not passed) |
| `agentintern report opinion <pr> --from <file> --head <sha>` | comment the independent verifier's opinion on an agent PR (advisory: no label changes), with an opinion marker |
| `agentintern report usage <issue> --from <agent JSON output>` | comment the agent run's model, tokens, cost and duration on the issue, with a usage marker |
| `agentintern review accept <issue>` / `review rework <issue> --reason` | human decision (writes a marker for metrics) |
| `agentintern task list [--remote\|--local] [--state open\|closed\|all] [--label <name>] [--json]` | tasks on the ALM and pulled locally, grouped by flow state, with worktree, branch and uncommitted changes |
| `agentintern task show <issue>` | one task: flow state, labels, assignees, comment count, local folder, spec |
| `agentintern task pull\|dispatch\|done <issue>` | human ⇄ agent handoff |
| `agentintern task clean [<issue> ...] [--dry-run]` | delete local task folders (and worktrees) of closed tasks (all of them, or only the given issues); skips open, missing or dirty ones |
| `agentintern claim pr\|issue <n> --session <id> [--purpose] [--ttl]` / `release [<kind> <n>]` / `claims` | lock a PR or issue for one local session so parallel sessions skip it; expires after 30 min unless renewed; stored in the git common dir, shared by all worktrees |
| `agentintern metrics` / `weekly` | metrics and weekly report |
| `agentintern stuck [--comment]` | stuck-task detection |
| `agentintern hook pre-tool-use\|stop` | Claude Code hooks (audit log, policy, required report) |
| `agentintern log verify` | verify the hash-chained audit log |
| `agentintern language` | print the resolved output language |

## Output language

Reports, the audit, classification, the weekly report and the automatic ALM comments come in English (`en`) or
Traditional Chinese (`zh-TW`). Agents are told to write PR descriptions, issue comments and report prose in the same
language.

```bash
agentintern --language zh-TW report render .agentintern/out/verify.json   # one command
AGENTINTERN_LANGUAGE=zh-TW agentintern weekly                              # one shell / CI job
```

```toml
[project]
language = "zh-TW"   # the whole repo, local and remote agents alike
```

Resolution order: `--language` > `AGENTINTERN_LANGUAGE` > `[project] language` > `en`. Whatever the language, the
machine contract stays English — markers, JSON keys, enum values, labels — so metrics and the CI report gate keep
working. Acceptance criteria are quoted verbatim, never translated.

## Lifecycle of an issue

```
Human: write the spec (issue template requires acceptance criteria)
 └─ label agent-ready ─▶ agent.yml: classify ─┬─ complex → reasons posted to the issue, label removed
                                              └─ routine → Claude Code implements
                                                        ├─ done → verify report + PR → CI + report gate
                                                        │          └─ CI fails → feedback.yml routes it back → agent fixes
                                                        └─ can't → blocked report (one of six) + finished work pushed anyway
Human: review accept / rework, or task pull to take over locally → split into subtasks → task dispatch back
```

## Open-source / free components only

| Role | Typical enterprise options | agentintern MVP |
|---|---|---|
| ALM | Azure DevOps, Jira, GitLab | GitHub Issues/PRs (adapter interface ready for ADO, GitLab) |
| CI/CD | Azure Pipelines, Jenkins, GitLab CI | GitHub Actions |
| Remote agent runtime | Hosted agent platforms | [claude-code-action](https://github.com/anthropics/claude-code-action) (later: self-hosted Agent SDK runner) |
| Test environment | Self-managed Kubernetes | GitHub Pages status page (later: kind/k3d + Helm review app) |
| Dashboard | Agent-platform dashboards | Weekly report + static status page |
| Audit log | SIEM | hash-chained JSONL + Actions artifact (later: MinIO Object Lock / Loki) |
| Secrets | Cloud key vaults | GitHub Secrets (later: SOPS + age) |

The only paid item is the model API.

## Dogfooding

This repo manages itself with agentintern: `agentintern audit --evidence` currently rates it **S3**, and the weakest
premise is feedback (no CI failure has restarted the agent yet). CI blocks any PR that drops the stage below S2.
See [docs/DOGFOODING.md](docs/DOGFOODING.md).

## Docs

- [Architecture](docs/ARCHITECTURE.md)
- [Roadmap](docs/ROADMAP.md)
- [Glossary](docs/GLOSSARY.md)
- [Maintainer guide](docs/MAINTAINER.md)
- [ADRs](docs/adr/)

Every doc has a Traditional Chinese version in `docs/zh-tw/`, except ADRs, which are English only. CI fails when a translation falls behind.

License: [Apache-2.0](LICENSE).
