# External pilot

**English** | [繁體中文](zh-tw/PILOT.md)

Phase 1 of #154 (#192): a read-only inventory of three public repositories that are not agentintern, to see how much
`agentintern init` changes, which steps the docs leave out, and how accurate `agentintern audit` is on someone else's
project. It says nothing about the quality of those projects.

Run on 2026-12-24 with agentintern 0.2.0 at `54dd34f`.

## Summary

- Stage: **S0 before `init`, S1 after it, in all three**. The step up comes entirely from the unfilled `CLAUDE.md`
  that `init` writes.
- Of the 45 results after `init` (15 checks × 3 repos): **32 correct, 10 wrong, 3 cannot tell**.
- None of the three can install the remote agent and the verifier today.

## Repositories

| Kind | Repository | Commit | Commit date |
|---|---|---|---|
| Stable system | [ueberdosis/hocuspocus](https://github.com/ueberdosis/hocuspocus) | `2fc7c98b26dc24174eee77229e50985a368e7d27` | 2026-12-17 |
| Legacy system | [OpenUserJS/OpenUserJS.org](https://github.com/OpenUserJS/OpenUserJS.org) | `bf6aeb85192c0789a3453ad795284c6e4616428d` | 2026-12-19 |
| Early MVP | [replynodes/jev-web-analyzer](https://github.com/replynodes/jev-web-analyzer) | `379342c44359bb3c177a807a1311bbfd293ceaa2` | 2026-11-20 |

## Method

Each repository was shallow-cloned and only read. None of its code, tests, install scripts, hooks or submodules was
run, and nothing was written to it on GitHub (no fork, issue or pull request). Issue counts and check runs were read
with read-only `gh` queries on the same day. The steps came from `README.md` and `docs/MAINTAINER.md`; where they
stop, see the next section.

```bash
scripts/dev-up.sh                        # in the agentintern clone (README, Quick start)
.venv/bin/agentintern -C <copy> audit    # before init, as a baseline
.venv/bin/agentintern -C <copy> init
.venv/bin/agentintern -C <copy> audit    # and again with --json
```

Not run: `kind-up.sh` (optional), `labels sync` (writes to GitHub), `classify`, `auto-dispatch`, the Claude Code
plugin, `audit --evidence` and `audit --agent`.

A result is **correct** when it matches what the files at that commit show, **wrong** when they contradict it, and
**cannot tell** when the answer depends on something outside the repository.

## Steps the docs leave out

Each of these had to be guessed.

1. **Calling the CLI from another repository.** Quick start installs agentintern inside its own clone and then says
   to run `init` "in your repo". Neither doc says to activate that environment or to call `.venv/bin/agentintern` by
   path.
2. **Pointing at the target.** `-C <path>` appears in `agentintern --help` but in neither doc.
3. **What `init` changes.** The README lists the files it creates, not that it also appends to `.gitignore`.
4. **What to do between `init` and `audit`.** Only the `Next:` line that `init` prints says to fill in `CLAUDE.md`.
5. **What to commit and configure.** Neither doc says whether to commit the new files, or how to set `[alm] repo`,
   `agent_login` and `[risk] high_paths`.
6. **`.claude/settings.json`.** Stage S2 requires it, `init` does not create it, and the docs do not say how to.
7. **Remote agent, verifier and ops.** The README describes the issue lifecycle, but neither doc says how to install
   the workflows in another repository.

## What `init` changed

The same in all three: four new files and five lines appended to `.gitignore`. No existing line changed.

| File | Change |
|---|---|
| `.agentintern/config.toml` | new, 14 lines |
| `CLAUDE.md` | new, 34 lines |
| `.worktreeinclude` | new, 3 lines |
| `.github/ISSUE_TEMPLATE/agent-task.yml` | new, 38 lines |
| `.gitignore` | 5 lines appended |

## Audit results

### After init

Each cell is the status `audit` reported and the manual verdict.

| Check | Stage | hocuspocus | OpenUserJS.org | jev-web-analyzer |
|---|---|---|---|---|
| `knowledge.doc` | S1 | ✅ wrong | ✅ wrong | ✅ wrong |
| `knowledge.commands` | S2 | ✅ wrong | ✅ wrong | ✅ wrong |
| `env.devup` | S2 | ✅ wrong | ❌ correct | ❌ correct |
| `env.worktree` | S2 | ✅ correct | ✅ cannot tell | ✅ correct |
| `verify.tests` | S2 | ✅ correct | ❌ correct | ❌ wrong |
| `perm.settings` | S2 | ❌ correct | ❌ correct | ❌ correct |
| `verify.ci` | S3 | ⚠️ wrong | ⚠️ wrong | ❌ correct |
| `verify.deploy` | S3 | ❌ correct | ❌ cannot tell | ❌ cannot tell |
| `verify.report` | S3 | ❌ correct | ❌ correct | ❌ correct |
| `req.template` | S3 | ✅ correct | ✅ correct | ✅ correct |
| `perm.identity` | S4 | ❌ correct | ❌ correct | ❌ correct |
| `feedback.ci` | S4 | ❌ correct | ❌ correct | ❌ correct |
| `feedback.stuck` | S4 | ❌ correct | ❌ correct | ❌ correct |
| `scale.metrics` | S5 | ❌ correct | ❌ correct | ❌ correct |
| `scale.evals` | S5 | ❌ correct | ❌ correct | ❌ correct |
| **Stage** | | S1 | S1 | S1 |

Seven checks have the same basis in all three, and account for 21 of the 32 correct results:

| Check | Basis |
|---|---|
| `perm.settings` | no `.claude/` directory |
| `verify.report` | no workflow or skill produces or checks a verify report |
| `perm.identity` | `agent_login` in the new `.agentintern/config.toml` is empty |
| `feedback.ci` | no `workflow_run` workflow |
| `feedback.stuck` | no scheduled detection of stuck tasks (`lock-threads.yml` in OpenUserJS.org is scheduled but locks closed issues) |
| `scale.metrics` | no workflow runs `agentintern metrics` or `weekly` |
| `scale.evals` | no `evals/` directory |

### Before init

The stage is S0 in all three. Four results differ from the table above:

| Check | Result and verdict |
|---|---|
| `knowledge.doc` | ❌ correct in all three: there is no `CLAUDE.md` or `AGENTS.md`. The knowledge sits elsewhere (`CONTRIBUTING.md`, `README.md`, `.github/CONTRIBUTING.md`), which `audit` does not read |
| `knowledge.commands` | ❌ correct in all three, for the same reason |
| `env.worktree` | ⚠️ in all three: correct for jev-web-analyzer (it needs `.env.local`), correct for hocuspocus (the file is missing, though nothing to copy was found), cannot tell for OpenUserJS.org |
| `req.template` | ❌ correct in all three: no existing template has an acceptance criteria field |

### hocuspocus

| Check | Basis |
|---|---|
| `knowledge.doc` | `CLAUDE.md` is the template: an `Architecture` heading with only a comment under it. No architecture description was found in `README.md` or `CONTRIBUTING.md` |
| `knowledge.commands` | the template holds only commented Maven examples; the real commands are at `CONTRIBUTING.md:18-27` |
| `env.devup` | `docker-compose.yml:3-7` starts Redis only; `pnpm install` is still a separate step (`CONTRIBUTING.md:18`) |
| `env.worktree` | no code loads a local env file (no `dotenv` or `--env-file`); CI passes the Redis settings as environment variables (`.github/workflows/build.yml:75-76`) |
| `verify.tests` | 107 TypeScript files under `tests/`; `package.json:44` `"test": "ava"` |
| `verify.ci` | `.github/workflows/build.yml:10` runs on `pull_request` and `:73` runs `pnpm test`; it should be ✅ |
| `verify.deploy` | a library: `.github/workflows/publish.yml` publishes npm packages, and no test environment is configured |
| `req.template` | `agent-task.yml` from `init` requires it; the three existing Markdown templates have no such field |

### OpenUserJS.org

| Check | Basis |
|---|---|
| `knowledge.doc` | `CLAUDE.md` is the unfilled template |
| `knowledge.commands` | the template holds no real command; `.github/CONTRIBUTING.md:53` has `npm start` and no test command exists |
| `env.devup` | MongoDB, an OAuth application and an edit to `models/settings.json` are all manual (`.github/CONTRIBUTING.md:27-53`) |
| `env.worktree` | settings come from environment variables and a tracked file, not an env file; whether the generic list is enough cannot be seen |
| `verify.tests` | no test files, and `package.json` has no `test` script |
| `verify.ci` | the only workflows are `lock-threads.yml` and `manage-unlabeled-issues.yml`; neither builds or tests, so it should be ❌ |
| `verify.deploy` | no deploy workflow; how the site is deployed is not in the repository |
| `req.template` | `agent-task.yml` from `init` requires it; the three existing forms have no such field |

### jev-web-analyzer

| Check | Basis |
|---|---|
| `knowledge.doc` | `CLAUDE.md` is the unfilled template; `README.md:263` has an `Architecture` section that `audit` does not read |
| `knowledge.commands` | the template holds no real command; the real ones are under "Run the checks" (`README.md:203`) |
| `env.devup` | `pnpm install`, creating `.env.local` by hand, then `pnpm dev` |
| `env.worktree` | the app needs `.env.local` (`README.md:180`), which the generated list includes |
| `verify.tests` | 28 `*.test.ts` files sit next to the source in `app/`, `components/`, `lib/` and `scripts/`; `package.json:12` `"test": "vitest run"` |
| `verify.ci` | no `.github/` directory, and the pinned commit has no check runs |
| `verify.deploy` | no deploy configuration, yet the README links a live demo, so it is deployed from somewhere else |
| `req.template` | `agent-task.yml` from `init` requires it; the repository had no template |

## Problems found

Listed here only; no issue was opened and no code changed. Paths are in agentintern at `54dd34f`.

1. **The unfilled `CLAUDE.md` passes.** `knowledge.doc` and `knowledge.commands` match the template's headings, so
   `init` alone moves a repository from S0 to S1 (3 of 3).
2. **The template states things that are not true.** It tells agents to run `scripts/dev-up.sh`, which none of the
   three has, and to branch from `main`, while OpenUserJS.org's default branch is `master`
   (`src/agentintern/scaffold.py:46`, `:51`).
3. **`pnpm test` is not recognised as a test command in CI** (`src/agentintern/audit/checks.py:47-49`).
4. **Tests next to the source are not found**: only five fixed paths from the root count (`checks.py:100`).
5. **Any workflow turns `verify.ci` into ⚠️, and ⚠️ counts as met** unless `--strict` is given
   (`src/agentintern/audit/engine.py:27-28`).
6. **A `docker-compose.yml` counts as a one-command environment**, even one that starts a single service
   (`checks.py:80`).
7. **The default `high_paths` miss the sign-in code.** `**/auth/**` matches a directory, not
   `packages/common/src/auth.ts`, `controllers/auth.js` or `libs/passportVerify.js`.
8. **The issue template's examples are about agentintern itself** (`scaffold.py:91`, `:101`).
9. **`main` is assumed as the base branch**: by the defaults of `task pull --base` (`src/agentintern/cli/task.py:135`)
   and `report draft --base` (`src/agentintern/cli/report.py:128`), the check whether an agent branch is ahead
   (`src/agentintern/alm/github.py:138`), the base of an eval case (`src/agentintern/evals.py:48`) and the verifier
   workflow (`.github/workflows/verifier.yml:74`). In a repository without `main`, such as OpenUserJS.org, a routine
   task with an agent branch but no open pull request would make that ahead check fail; `auto-dispatch` does not catch
   it (`src/agentintern/autodispatch.py:57`), so the run would end with an error and dispatch nothing. This comes from
   reading the code; it was not run.

## Before phase 2

### Needed for all three

- **Stage S2.** `classify` calls every task complex while the repository is below S2, and below S3 for a high-risk
  task or one whose criteria need integration (`src/agentintern/classify.py:178-185`); `auto-dispatch` and
  `agent.yml` go by that verdict. All three are at S1 after `init`. What each still fails is in its table below.
- **An install path for the remote agent.** `init` writes no workflow. Copying `agent.yml` does not work as it is: it
  runs `pip install -e ".[dev]"` on Python (`:53-54`), and its prompt names the agentintern repo, `pytest` and `ruff`
  (`:74-77`). It needs a `CLAUDE_CODE_OAUTH_TOKEN` secret.
- **The hooks and report skills.** In agentintern, its own `.claude/settings.json` wires in the required report and the
  deny policy, and `init` does not write that file. `plugin/` ships the same two hooks and the `verify-report` and
  `blocked-report` skills that the `agent.yml` prompt asks for (`:79-82`), and the README shows how to load it with
  `--plugin-dir`; the remote workflow would have to install the CLI and load or copy them. The `permissions` allow and
  deny lists, which `perm.settings` looks for, still have to be written.
- **An install path for the verifier.** `verifier.yml` waits for a workflow named `ci` (`:5`) with a job named `test`
  (`:46`), looks up its runs by the file name `ci.yml` (`:42`), reads development dependencies from `pyproject.toml` (`:62`), and runs scripts and `verifier.md` taken from
  the target repository (`:77`, `:82`). `feedback.yml` and `ops.yml` also install agentintern from the checkout.
- **A repository the maintainer can write to**, a fork or a copy, because nothing is written upstream. A fork has Issues
  turned off by default, so they have to be turned on first in its
  [repository settings](https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/enabling-features-for-your-repository/disabling-issues)
  (the default is unconfirmed: we found no GitHub documentation that states it). Workflows
  [do not run in a fork until Actions is enabled](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows),
  scheduled ones are
  [disabled by default in a fork of a public repository](https://docs.github.com/en/actions/how-tos/manage-workflow-runs/disable-and-enable-workflows),
  and enabling Actions also brings the project's own workflows with it.
- **Tasks written with acceptance criteria.** The fork's issues are its own, and `classify` calls an issue without an
  acceptance criteria section complex, so it is not dispatched.
- **A filled-in `CLAUDE.md` and `high_paths`.**
- **Revocable tokens for the trial.** The agent job would install and run the target project's code, dependencies
  included, while it is given `CLAUDE_CODE_OAUTH_TOKEN` and `contents: write` (`agent.yml:26`, `:71`), and
  `AGENTINTERN_BOT_TOKEN` if one is set (`:48`). Whether the action keeps them from child processes was not checked.
  Use tokens that can be revoked, and revoke them when the trial ends.

### hocuspocus

| Question | Answer |
|---|---|
| Remote agent and verifier | Not installable. Needs Node 22 or later, the pinned pnpm and a Redis service. Its CI is `build.yml`, named `build`, so neither the workflow name nor the file name matches and the verifier would not start without changing either side; changing theirs would miss the #154 standard that existing CI keeps working unchanged |
| How tests run | `pnpm install`, `docker compose up -d`, `pnpm test`; CI does the same on Node 22 and 23. Not run here |
| Where issues come from | 17 open issues upstream, none with an acceptance criteria section; forms are Markdown and blank issues are disabled |
| Also | `publish.yml` runs on every push to `main`: disable it in the fork before enabling Actions |
| Failing for S2, S3 | S2: only `perm.settings` (`env.devup` passes, although it is judged wrong above). S3 also: `verify.deploy`, `verify.report` |

### OpenUserJS.org

| Question | Answer |
|---|---|
| Remote agent and verifier | Not installable. There is also no test job, and the verifier only starts after one passes |
| How tests run | There are none. No lockfile (`package-lock.json` is in `.gitignore:22`), Node `>=24.13.0 <25`, and running the app needs MongoDB and an OAuth application. A person has to build a test harness first: nothing is dispatched below S2 |
| Where issues come from | 80 open issues upstream, none with an acceptance criteria section |
| Also | `manage-unlabeled-issues.yml` closes and locks a new issue that has no label and was not opened by an owner or member; `agent-task.yml` sets no label. Default branch is `master` |
| Failing for S2, S3 | S2: `env.devup`, `verify.tests`, `perm.settings`. S3 also: `verify.deploy`, `verify.report` |

### jev-web-analyzer

| Question | Answer |
|---|---|
| Remote agent and verifier | Not installable. A CI workflow has to be written first; the verifier looks for `ci.yml`, named `ci`, with a job `test` |
| How tests run | `pnpm install`, then `pnpm test`, `pnpm type-check`, `pnpm lint`, `pnpm build`. No test file reads `AI_GATEWAY_API_KEY`; whether they pass without it was not run |
| Where issues come from | 2 open issues upstream, one with acceptance criteria: fewer than the five tasks needed, so the maintainer has to write them |
| Also | The README already has the architecture and check commands to copy into `CLAUDE.md` |
| Failing for S2, S3 | S2: `env.devup`, `verify.tests`, `perm.settings`. The tests exist, so `verify.tests` needs a file under one of the five fixed paths or a fix in agentintern (problem 4). S3 also: `verify.ci`, `verify.deploy`, `verify.report` |

## Difficulties during an install

Record every difficulty met while connecting a repository to agentintern — installation, environment, adding tests, CI,
permissions, the verifier or other automation — including the unsolved ones, so that the next install with the same
conditions starts from what worked. The steps are in
[Installing agentintern in another repository](MAINTAINER.md#installing-agentintern-in-another-repository).

Write it down when it happens, from the blocked reports, CI logs, the audit log and your own manual steps. Each
repository gets a subsection here with one row per difficulty, in one pull request per repository; merge it before
starting the next repository.

| Conditions and stage | What happened and why | What was tried | What worked | Next time |
|---|---|---|---|---|
| language, package manager, tests and CI or not, default branch; the step by name, for example "installing the verifier workflow" | what you saw and the cause, or that you are not sure | including what failed, and why | how it was solved and how long it took, or "unsolved" | what to do first on a project with the same conditions |

- When a repository is done, merge the rows of one kind into "in this situation, do this", saying on which repository it
  worked. Mark what was tried on one repository only.
- What every user needs goes into `README.md` or `MAINTAINER.md` before the next repository; what only some conditions
  need stays here.
- This repository is public: no token, personal or employer data, or details of an unpatched security gap (name the
  category only). Summarise in your own words; do not paste raw logs. Ask before naming another developer's repository.
