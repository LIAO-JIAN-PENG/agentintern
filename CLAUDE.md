# agentintern

An environment toolkit that gives teams a *reason* to trust coding agents. This repo manages itself with agentintern (dogfooding):
the file you are reading is the agent's "knowledge" premise.

## Architecture

```
src/agentintern/
  premises.py    six premises, stages S0–S5 — the single source of definitions; other modules reference it
  config.py      .agentintern/config.toml loader and defaults; resolves the output language
  i18n/          message catalogs (en, zh_tw) for every human-facing string; i18n.t(language, key)
  markers.py     the <!-- agentintern:... --> comment-marker contract: the only place that writes or parses one
  workflow.py    label state machine: every ALM label transition (report post, accept, rework, take over, hand back)
  audit/         readiness audit: model (Check, AuditResult) · checks (CHECKS registry) · engine (stage) · evidence (--evidence) · agent (--agent)
  classify.py    pre-dispatch classification (routine / complex, risk, required stage, task type)
  reports.py     verify report / blocked report: schema validation, render, extract from a PR body
  opinion.py     independent verifier's advisory opinion: validate and render the comment it leaves on an agent PR
  task.py        human ⇄ agent handoff (pull / dispatch / done, branch = agent/<issue>-<slug>)
  claims.py      per-item locks so parallel local operator sessions skip what another one is handling
  metrics.py     KPIs and weekly report (ALM labels, markers, `Caused by: #<n>` in issue bodies, `alm.reverts`)
  scaffold.py    `agentintern init` templates
  hooks.py       Claude Code hook entry points (audit log, policy, Stop requires a report)
  audit_log.py   hash-chained audit log
  alm/           ALM adapters: base (interface), github (gh CLI), local (JSON file); PROVIDERS registry
  cli/           one module per command group, each exposes register(sub); parsing and output only
plugin/          Claude Code team plugin (skills, agents, hooks)
.github/         CI, remote agent, independent verifier, feedback loop, ops, status page deploy
templates/workflows/  workflows to copy into another repo; values to fill are written __FILL_<NAME>__
                      and listed at the top of each file
```

Layering rules:
- `cli.py` → other modules; other modules must **not** depend on `cli.py`.
- Only `alm/` may talk to an ALM (GitHub/ADO); everything else goes through the `alm.base.ALM` interface.
- Only `markers.py` contains the `<!-- agentintern:` literal; only `workflow.py` decides which labels a transition sets.
- These three rules are enforced by `tests/test_layering.py`.

Extension points (one place each):
- New premise or stage condition → `premises.py` + `CHECKS` in `audit/checks.py` + its texts in every `i18n/` catalog.
- New human-facing string → a key in every `i18n/` catalog (`tests/test_i18n.py` checks keys and placeholders).
- New output language → `i18n/<code>.py` + one entry in `i18n.CATALOGS` + an arm in the `case` of
  `.github/verifier/run.sh` (the language of the verifier's findings).
- New audit evidence source (e.g. `--evidence`) → a new module in `audit/`, wired in `audit/engine.py`.
- New ALM (ADO, GitLab) → `alm/<name>.py` implementing `alm.base.ALM` + one entry in `alm.PROVIDERS`.
- New CLI command → `cli/<name>.py` with `register(sub)` + add it to `COMMANDS` in `cli/__init__.py`.
- New label transition → a function in `workflow.py`; new marker → `markers.marker(...)`.

## Build

```bash
scripts/dev-up.sh          # create .venv and pip install -e ".[dev]"
scripts/kind-up.sh         # local kind cluster: dev writable, prod read-only (up / status / down)
```

## Test

```bash
pytest -q                  # all tests, must be green
ruff check src tests
agentintern audit --min-stage S2   # dogfood gate: this repo must not regress
```

## Conventions

- **Language**: the maintainer works in Traditional Chinese (ADR-0009). Write issues, PRs, comments and commit
  messages in zh-TW, keeping technical terms in English. Code (identifiers, file and branch names, comments, the `en`
  catalog) and the product (`plugin/`, scaffold templates, issue and PR templates, this file) are English.
- **Docs and usage guides are bilingual**: English is the source of truth; `README.md`, `docs/*.md` and
  `evals/README.md` each ship a Traditional Chinese translation under `docs/zh-tw/` (`docs/X.md` → `docs/zh-tw/X.md`,
  `evals/README.md` → `docs/zh-tw/evals/README.md`), linked both ways at the top; links inside a translation point to translations. Change both in the same commit, then run
  `scripts/docs_sync.py <english file>` to stamp the translation; `tests/test_docs_sync.py` fails on a missing or
  outdated one. Never stamp without updating the translation.
- **Code is docs**: no comments unless truly necessary. Express intent through names, types, small
  functions and tests. A comment is allowed only for a *why* the code cannot say (a non-obvious
  constraint, a workaround with a link). Never comment *what* the code does; never leave commented-out code.
- Zero runtime dependencies (standard library + git + gh CLI only). Adding a dependency = high risk, justify it in the issue.
- Every new behavior needs a test; test ALM interaction with `LocalALM` or an injected fake runner, never real APIs.
- Branch: `agent/<issue>-<slug>` (e.g. `agent/12-audit-evidence`), always based on `main`, one PR per issue, no
  stacked PRs; commit messages reference the issue (`#12`). Planning rules: `docs/DOGFOODING.md`.
- ADRs (`docs/adr/`, English only) only for decisions that pass the bar in `docs/adr/README.md`; otherwise use the
  PR's `## Decision` section.

## Before stopping (remote agents must read)

Always deliver a report — the Stop hook checks for it:
- Done → skill `verify-report` → `.agentintern/out/verify.json`
- Can't finish → skill `blocked-report` → `.agentintern/out/blocked.json`

## Do not touch

`src/agentintern/audit_log.py`, `src/agentintern/hooks.py`, `.github/workflows/**`, `pyproject.toml`
— these are the foundation of trust; any change is high risk and needs human code review.
