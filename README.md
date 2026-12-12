# agentflow

**English** | [繁體中文](README.zh-TW.md)

> Upgrade git-flow to **agent-flow**: not making agents write more code, but putting the team's judgment into the
> environment, so you have **a reason** to trust that the agent will do the right thing.

> "It's all about trust. Not blind trust, but investing in the agent's environment so you have a reason to believe
> it will do the right thing."
> — paraphrased from Lauren Tan (@poteto), talk *All Code Is Slop (Except Mine)*

## Why

After adopting an agent platform, most of what teams hit is not a tooling problem — the conditions the agent needs
are simply not in place yet:

| Symptom on the ground | Root cause | What agentflow does |
|---|---|---|
| The agent says "I can't" and nobody knows where it got stuck | No structured exit for failure | **Blocked report**: enforced by the Stop hook, one of six categories → infrastructure backlog |
| Development takes 2–5× longer | Tasks dispatched beyond what the repo supports | **Audit + classification**: dispatch only "routine" tasks that match the stage |
| Verification is still manual | Humans judge right and wrong | **Verify report**: evidence for every acceptance criterion, checked by a CI gate |
| KPIs measure usage | Input mistaken for output | **Metrics**: accepted, first-pass rate, blocked rate by category, intervention time |
| Complex tasks stall remotely | No path to take over locally | **task pull / dispatch / done**: human ⇄ agent handoff on the same branch |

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
agentflow init                 # create config, CLAUDE.md, issue template, .worktreeinclude in your repo
agentflow audit                # audit: current stage, weakest premise, list of gaps
agentflow labels sync          # create agent-ready / agent:blocked / blocked:<category> labels on GitHub
agentflow classify 12          # pre-dispatch classification (exit 0 = routine, can be labeled agent-ready)
```

## Commands

| Command | Purpose |
|---|---|
| `agentflow audit [--json] [--strict] [--min-stage S2]` | six-premise audit, CI gate |
| `agentflow classify <issue> [--comment --label]` | pre-dispatch classification |
| `agentflow report validate\|render\|post\|extract\|example` | verify report / blocked report |
| `agentflow review accept\|rework <issue> --reason` | human decision (writes a marker for metrics) |
| `agentflow task pull\|dispatch\|done <issue>` | human ⇄ agent handoff |
| `agentflow metrics` / `weekly` | metrics and weekly report |
| `agentflow stuck [--comment]` | stuck-task detection |
| `agentflow hook pre-tool-use\|stop` | Claude Code hooks (audit log, policy, required report) |
| `agentflow log verify` | verify the hash-chained audit log |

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

| Role | Typical enterprise options | agentflow MVP |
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

This repo manages itself with agentflow: `agentflow audit` currently rates it **S3**, and the weakest premise is
permission (no dedicated agent identity yet). CI blocks any PR that drops the stage below S2.
See [docs/DOGFOODING.md](docs/DOGFOODING.md).

## Docs

- [Architecture](docs/ARCHITECTURE.md)
- [Roadmap](docs/ROADMAP.md)
- [ADRs](docs/adr/)

Every doc has a Traditional Chinese version next to it (`*.zh-TW.md`).

License: Apache-2.0 (add the LICENSE file with GitHub's license picker when creating the repo).
