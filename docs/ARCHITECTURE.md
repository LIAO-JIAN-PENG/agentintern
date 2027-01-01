# Architecture

**English** | [繁體中文](zh-tw/ARCHITECTURE.md)

## Design principles

1. **Trust is earned by the environment, not demanded.** Every feature must answer: what *reason* does it give people
   to trust the agent?
2. **Deterministic baseline + agent judgment.** Whatever rules can decide (does a file exist, labels, schemas) is decided
   by rules first — cheap and regression-testable. What needs judgment goes to a skill that emits the same format. An
   agent may not overturn a rule's ❌.
3. **Failure must have a shape.** "I can't" is not an end state; the six blocked-report categories are the index of the
   infrastructure backlog.
4. **The platform is replaceable.** Every ALM operation goes through `alm.base.ALM`; metrics read only what that
   interface returns (labels, comment markers, issue bodies, reverts), so switching platforms does not touch metrics.
5. **Local and remote share one set of rules.** Same CLAUDE.md, skills and hooks; local runs with a human present,
   remote runs unattended, and the only difference is `AGENTINTERN_REQUIRE_REPORT`.
6. **Zero runtime dependencies.** Installs on air-gapped networks; the only external tools are git and gh (or the
   platform's CLI).
7. **Code is docs.** Intent lives in names, types, small functions and tests. Comments exist only for a *why* the code
   cannot say, and are marked `# why:`. `tests/test_no_comments.py` enforces this for `src/`; ruff `ERA` catches
   commented-out code.

## Layers

```
┌───────────────────────────────────────────────────────────────────────────┐
│ Runtime      Claude Code (local) | claude-code-action / Agent SDK (remote) │
├───────────────────────────────────────────────────────────────────────────┤
│ Shared setup CLAUDE.md · plugin/skills · plugin/agents · .claude/settings  │
├───────────────────────────────────────────────────────────────────────────┤
│ Policy       hooks.py: PreToolUse (audit log + deny policy) · Stop (report) │
│              audit_log.py: hash chain, also shipped to storage the agent    │
│              cannot write                                                   │
├───────────────────────────────────────────────────────────────────────────┤
│ Domain       premises · markers · workflow · audit · classify · reports ·   │
│              task · metrics                                                 │
├───────────────────────────────────────────────────────────────────────────┤
│ ALM adapters github (gh CLI) · local (JSON) · ado/gitlab (planned)          │
└───────────────────────────────────────────────────────────────────────────┘
```

## Module map and extension points

```
src/agentintern/
  premises · config            definitions and configuration (no dependencies on other modules)
  markers                      comment-marker contract (write + parse)
  i18n/   en · zh_tw             message catalogs for every human-facing string
  workflow                     label state machine (every transition in one place)
  audit/  model · checks · engine · evidence · agent
  classify · reports · task · metrics · scaffold
  hooks · audit_log            policy layer (human code review required)
  alm/    base · github · local · PROVIDERS registry
  cli/    one module per command group, register(sub)
```

| To add… | Touch only | Guarded by |
|---|---|---|
| a premise or stage condition | `premises.py`, `CHECKS` in `audit/checks.py`, texts in every `i18n/` catalog | `tests/test_audit.py`, `tests/test_i18n.py` |
| a human-facing string | a key in every `i18n/` catalog, `i18n.t(language, key)` | `tests/test_i18n.py` |
| an output language | `i18n/<code>.py` + one entry in `i18n.CATALOGS` + an arm in `.github/verifier/run.sh` | `tests/test_i18n.py`, `tests/test_verifier_workflow.py` |
| an audit evidence source (like `--evidence`) | new module in `audit/`, wired in `audit/engine.py` | — |
| an ALM (ADO, GitLab) | `alm/<name>.py` + one entry in `alm.PROVIDERS` | `tests/test_layering.py` |
| a CLI command | `cli/<name>.py` with `register(sub)` + `COMMANDS` | — |
| a label transition or marker | `workflow.py` / `markers.py` | `tests/test_workflow.py`, `tests/test_layering.py` |

`tests/test_layering.py` enforces: only `cli/` imports `cli`; ALM implementations are reached only through the `alm`
package; only `markers.py` contains the marker literal. See [ADR-0006](adr/0006-module-layout-and-extension-points.md).
Output language: [ADR-0007](adr/0007-output-language.md).

The GitHub adapter never stores tokens: locally it relies on `gh auth login`, in Actions on `GITHUB_TOKEN` or a GitHub
App token. Agents should run under a dedicated identity (GitHub App or machine user), never a personal account.

## State machine (labels)

| Label | Meaning | Set by |
|---|---|---|
| `agent-ready` | passed classification, can be dispatched | human / `classify --label` / `task dispatch` |
| `agent:in-progress` | agent working | agent.yml |
| `agent:review` | awaiting human acceptance | `report post` (verify) / `task done` |
| `agent:blocked` + `blocked:<category>` | blocked | `report post` (blocked) |
| `agent:human-takeover` | taken over by a human | `task pull` |
| `agent:hold` | excluded from `auto-dispatch` only; manual `agent-ready` still works | human |
| `agent:rework` | sent back | `review rework` |
| `agent:accepted` | accepted | `review accept` |

Every transition lives in `workflow.py` and also writes a `<!-- agentintern:<event> ... -->` marker (built by
`markers.py`) into a comment; metrics are computed from the markers. Categories are English identifiers (`knowledge`, `environment`, `verification`, `permission`, `feedback`,
`requirement`); the parser also accepts the zh-TW names, so reports and markers written in Chinese still count.

## Whose records count

Records are read by who wrote them. "Repo members" are the owner, organization members and collaborators; "the
workflow" is `github-actions[bot]`; "the agent" is the account in `alm.agent_login`.

| Record | Read from |
|---|---|
| accept, rework, take over, hand back, `/intervention` | repo members |
| verify report | repo members, the agent |
| blocked report and blocked marker | repo members, the agent, the workflow |
| classify, auto-dispatch, usage, CI retry and other markers | repo members, the workflow |
| `Caused by` line, and an open hole issue to add to (by who opened the issue) | repo members, the agent, the workflow |

Fill in `alm.agent_login` with the login as GitHub shows it (for example `claude[bot]`): while it is empty, no account
counts as the agent. The account named there counts as the agent even when it is also a collaborator;
`github-actions[bot]` always counts as the workflow. `weekly` and `metrics --json` show how many records were skipped.

## Defects after acceptance

`weekly` and `metrics --json` count the accepted tasks that had a defect in the 14 days after acceptance. A task has one
when either of these happens in that window:

- A repo member, the agent or the workflow opens an issue naming it. Put `Caused by: #<task issue>` on its own line in the issue body, or fill in the
  `Caused by` field of the agent task template. Delete the line if the issue turns out not to be a bug: closing the
  issue does not remove it from the count, and comments are not read.
- Its merged pull request is reverted, with GitHub's Revert button or with `git revert` of the merge commit
  (`alm.reverts`).

Only tasks accepted at least 14 days ago are counted, in both numbers. The count covers the issues read (`--limit`,
300 by default) and the latest 1000 merged pull requests, not the `--days` window.

## Task type

`classify` gives every task a type (`bug`, `feature`, `docs`, `ci` or `unknown`), and `classify --comment` records it in
the classify marker.

To set it yourself, write `Type: <value>` on its own line in the issue body, without a list marker (`- Type: docs` is not
read), or add a `### Type` section holding the value. The accepted values are `bug`, `feature`, `docs` and `ci`; `bug fix`,
`documentation`, `ci and config`, `修 bug`, `新功能`, `文件` and `CI 與設定` mean the same. A declared type wins over the judged
one, and the classify comment lists a value that is not accepted. After editing the issue, run
`agentintern classify <n> --comment` again: `weekly` reads the record, not the issue.

Without a declared type, the first of these that applies decides:

- a `Caused by` line or a section with reproduction steps: `bug`
- every scope item names a path, and all are documentation paths: `docs`; all are CI or config paths: `ci`. In an item
  that already names a file, end a directory with `/`
- the `Goal` section starts with a verb such as "Add" (`feature`) or "Fix" (`bug`)

`weekly` and `metrics --json` count accepted and first-pass tasks per type, read from the latest classify record (see
"Whose records count"). A task without a record is `unknown`, even when its issue declares a type.

## Independent verifier (advisory)

When `ci` passes on an `agent/*` PR of this repo, `verifier.yml` runs a second agent that did not write the change. It
gets the issue, the PR description, the PR branch and recent issue history (content from non-members is removed or
blanked, so an empty field there is not a defect), works offline (`gh` and `claude` are stand-ins), runs what it needs
and returns an opinion: `mergeable` or `needs_changes`, with findings marked as confirmed by running or by reading.
`agentintern report opinion` posts it on the PR. It changes no label and blocks nothing: a human still decides.

The job that runs the PR's code has read-only permissions and takes its prompt and scripts from `main`; a separate job
with write permission only posts the validated opinion. The prompt is `.github/verifier/prompt.md` plus the method in
`plugin/agents/verifier.md`. It cannot see problems that appear only on GitHub (permissions, workflow triggers).

The prompt also describes the environment: which runtime and commands the verifier has. A repo provides its own in
`.agentintern/verifier-environment.md`; without that file it gets `.github/verifier/environment.md`, which describes this
repo. The file is read as it was where the PR left `main`, so a PR cannot change what its own verifier is told; an edit
applies to PRs that branch off, or take in the new `main`, after it is merged.

Findings are written in the language of `[project] language` in `.agentintern/config.toml`, read from the same place;
without a known one they are in English. Reading it takes a `python3` of 3.11 or newer; with an older one they are in
English too, and the log says why.

The PR's code runs only inside the agent's sandbox: every tool is installed before the PR is checked out, the PR is not
installed, and the agent's file tools may only read and write its work folder. An opinion that contains the model
token is dropped. It runs only for the first `ci` run on a commit, and only if its tests passed, so editing the PR description or
reopening the PR does not start it again; re-running that first run posts a second opinion.

## Known limitations (honest MVP list)

- **By default the audit checks "configured", not "working".** Having feedback.yml does not mean it actually routes
  failures back. `audit --evidence` checks recent CI runs (`verify.ci`), execution records for `feedback.ci`, `feedback.stuck` and
  `scale.metrics`, and that `alm.agent_login` opened a recent PR (`perm.identity`); it cannot tell whether that account
  is used only by the agent.
- The hash chain is tamper-evident, not tamper-proof; production must also ship the events to append-only storage the
  agent cannot write (Actions artifacts, S3 Object Lock, a log platform).
- `classify`'s automatability judgment is keyword rules; ⚠️ items need a skill or a human to decide.
- Intervention time relies on people commenting `/intervention 25m` and is underestimated; later it can be inferred from
  task pull → done.
