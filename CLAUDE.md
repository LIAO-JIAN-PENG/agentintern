# agentflow

An environment toolkit that gives teams a *reason* to trust coding agents. This repo manages itself with agentflow (dogfooding):
the file you are reading is the agent's "knowledge" premise.

## Architecture

```
src/agentflow/
  premises.py    six premises, stages S0–S5 — the single source of definitions; other modules reference it
  audit.py       readiness audit (static checks → stage + gaps)
  classify.py    pre-dispatch classification (routine / complex, risk, required stage)
  reports.py     verify report / blocked report: schema validation + render
  task.py        human ⇄ agent handoff (pull / dispatch / done, branch = agent/<id>)
  metrics.py     KPIs and weekly report (reads only ALM labels and <!-- agentflow:... --> markers)
  hooks.py       Claude Code hook entry points (audit log, policy, Stop requires a report)
  audit_log.py   hash-chained audit log
  alm/           ALM adapters: base (interface), github (gh CLI), local (JSON file)
  cli.py         argparse subcommands; parsing and output only, logic lives in the modules above
plugin/          Claude Code team plugin (skills, agents, hooks)
.github/         CI, remote agent, feedback loop, ops, status page deploy
```

Layering rules:
- `cli.py` → other modules; other modules must **not** depend on `cli.py`.
- Only `alm/` may talk to an ALM (GitHub/ADO); everything else goes through the `alm.base.ALM` interface.
- Adding a premise or stage condition touches only `premises.py` + `CHECKS` in `audit.py`.

## Build

```bash
scripts/dev-up.sh          # create .venv and pip install -e ".[dev]"
```

## Test

```bash
pytest -q                  # all tests, must be green
ruff check src tests
agentflow audit --min-stage S2   # dogfood gate: this repo must not regress
```

## Conventions

- **Language**: this is a global project — write everything in English by default (code, identifiers,
  user-facing messages, commit messages, issues, PRs, comments).
- **Docs and usage guides are bilingual**: English is the source of truth; every doc a human reads
  (README, docs/, usage guides) also ships a Traditional Chinese (zh-TW) version as `<name>.zh-TW.md`
  next to it. Update both in the same change; each file links to the other at the top.
- **Code is docs**: no comments unless truly necessary. Express intent through names, types, small
  functions and tests. A comment is allowed only for a *why* the code cannot say (a non-obvious
  constraint, a workaround with a link). Never comment *what* the code does; never leave commented-out code.
- Zero runtime dependencies (standard library + git + gh CLI only). Adding a dependency = high risk, justify it in the issue.
- Every new behavior needs a test; test ALM interaction with `LocalALM` or an injected fake runner, never real APIs.
- Branch: `agent/<issue>`; commit messages reference the issue (`#12`).

## Before stopping (remote agents must read)

Always deliver a report — the Stop hook checks for it:
- Done → skill `verify-report` → `.agentflow/out/verify.json`
- Can't finish → skill `blocked-report` → `.agentflow/out/blocked.json`

## Do not touch

`src/agentflow/audit_log.py`, `src/agentflow/hooks.py`, `.github/workflows/**`, `pyproject.toml`
— these are the foundation of trust; any change is high risk and needs human code review.
