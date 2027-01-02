# Regression eval set

**English** | [繁體中文](../docs/zh-tw/evals/README.md)

Every agent task that was accepted or sent back can become an eval case: give the same spec to a new model or new
agent command options and check whether the result regressed. Changes to skills and prompts are not covered yet (see
[Limits](#limits)).

Case format (`evals/<issue>.md`):

```markdown
---
source: "#12"
outcome: accepted | rework | blocked
base: 3f2a9c1   # origin/main commit just before the task was first dispatched
expected_category: verification   # only for blocked cases
---
## Spec
(original issue text, including acceptance criteria)

## Expected
- the verify report's criteria map one-to-one to the acceptance criteria
- or: the blocked report's category is "verification"
```

Once there are at least 10 cases, the S5 check `scale.evals` in `agentintern audit` passes.

Capture a finished task as a case:

```bash
agentintern eval capture 12          # writes evals/12.md
agentintern eval capture 12 --force  # overwrite an existing case
```

`outcome` is `accepted` (accept marker, no rework), `rework` (accept and rework markers) or `blocked` (the last report
is a blocked report, which also sets `expected_category`). `base` is the last `origin/main` commit before the first
dispatch signal (routine classification or `pull`). A task with no accept marker and no blocked report cannot be captured.

Re-run cases with the agent and compare the result:

```bash
agentintern eval run --case 12 --case 13   # specific cases (repeatable)
agentintern eval run --limit 3             # the first 3 cases
agentintern eval run --all                 # every case
```

Exactly one kind of selection is required; with none, the command fails and no agent is started. Every run spends
agent quota, so start with `--case` or `--limit` and use `--all` only before changing the model or the agent command.
For the 11 cases of this repo a full run is estimated at about US$1.6 (range 1.1–3.9) and about 9 minutes. This is an
estimate extrapolated from 8 remote-agent runs, not a measurement of `eval run`.

Each case gets a temporary git worktree at its `base` commit; the agent command runs there with the `## Spec` and an
instruction to write `.agentintern/out/verify.json` (done) or `.agentintern/out/blocked.json` (cannot finish). The
worktree is removed afterwards, whether the run passed or not. The command comes from `.agentintern/config.toml`:

```toml
[eval]
agent_command = 'claude --disallowedTools "Bash(gh:*),Bash(git push:*),Bash(agentintern report post:*)" -p --permission-mode acceptEdits --model claude-sonnet-5-5 --output-format json'  # the prompt is appended as the last argument
check_command = "pytest -q"                                 # tests the agent's change; empty by default (no check)
timeout_minutes = 30                                        # limit for the agent and for each check run (default 30)
```

An agent that exceeds `timeout_minutes` is terminated and its case fails with a timeout reason. The agent's stdout and
stderr are written to `.agentintern/out/eval-run/<issue>.log`, and each entry in `eval-run.json` has a `log` field
pointing to that file. Files under `.agentintern/out/eval-run/` are never treated as reports.

The default command pins the model to `claude-sonnet-5-5` (same as `.github/workflows/agent.yml`), asks for
`--output-format json`, and disallows `gh`, `git push` and `agentintern report post` Bash commands. The prompt also
tells the agent this is an eval re-run: write only the report file, and do not commit, push, open a PR or post a report.

When the log is JSON, each `eval-run.json` entry also has `duration_s`, `turns` and `cost_usd`; otherwise those three
are `null` and the case is judged as usual. The per-case output line shows the duration and cost (`-` when unknown).

Before the worktree is removed, the agent's changes against `base` (uncommitted edits and new files included, report
files under `.agentintern/out/` excluded) are saved to `.agentintern/out/eval-run/<issue>.diff`, and each entry in
`eval-run.json` has a `diff` field pointing to it.

If the case's `## Spec` has a `### Scope` section (a bullet list of files, directories or globs), any changed file
outside it fails the case, and the reason lists those files. A spec without a `### Scope` section skips this check.

## How a case is judged

`blocked` — a valid blocked report whose `category` equals `expected_category`.

`accepted` / `rework` — all of the following:

- a valid verify report in which every `## Expected` criterion has a matching criterion with status `pass`;
- the agent changed something compared with `base`;
- the check command, when set, shows no failure that `base` does not already have;
- no changed file outside `### Scope`, when the spec has one.

A missing or schema-invalid report fails, and so does a case whose changes git cannot read. One line per case is printed (case, outcome, pass / fail, every reason that
applies), the results are written to `.agentintern/out/eval-run.json`, and the exit code is 1 if any case failed.

### The check command

`[eval] check_command` is run without a shell. It runs first in a separate clean worktree at `base`, before the agent
starts, and again in the case's worktree after the diff is saved. Its output goes to
`.agentintern/out/eval-run/<issue>.check-base.log` and `<issue>.check.log`.

- If it cannot start or times out on `base`, the case fails and the agent is not started.
- If it passes after the change, the check passes. If it passed on `base` and now fails, the case fails.
- If it already fails on `base`, the names of the failed tests are compared. They are read from pytest's
  `short test summary info`. When they cannot be compared (another tool, an exit code other than 1, or a list that does
  not add up to pytest's totals), the case fails and the reason says so.
- Without a check command the run prints `check not run`.

Each result has a `check` field: `passed`, `failed`, `unknown`, `not_run` (blocked case, no change, or the run stopped
earlier) or `not_configured`.

## Keeping results

```bash
agentintern eval run --all --record        # also writes evals/results/<UTC time>.json
```

Commit that file to compare runs before and after a change. An existing file is never overwritten. It holds only:

- `date`, `rules_version` (changes when the judging rules do), `models` and `agent_command`;
- per case: `task`, `passed`, `failures` (codes), `check`, `cost_usd`, `duration_s`.

Logs, diffs and reason texts are not saved. In `agent_command` only the program name, the flag names and the values of
`--model`, `--fallback-model`, `--permission-mode`, `--disallowedTools`, `--allowedTools`, `--tools`, `--output-format`,
`--setting-sources`, `--effort` and `--max-turns` are kept; every other value, and any value containing a path, becomes
`<redacted>`, so two commands that differ only there look the same. The check command is not recorded.

Failure codes: `no_report`, `bad_report`, `criteria`, `category`, `no_change`, `diff_error`, `scope`, `check_failed`,
`check_unknown`, `check_timeout`, `check_error`, `agent_error`, `agent_timeout`, `worktree`.

Compare case by case between records with the same `rules_version`. Agent runs vary, so re-run a newly failing case
before concluding that it regressed, and keep every record rather than only the best one.

## Limits

- The check command runs the code the agent changed with your account's permissions: the agent's tool restrictions do
  not apply to it, and nothing sandboxes it.
- An agent can pass by deleting or weakening a failing test, or by changing the test configuration. Read the diff.
- Passing tests do not show that the acceptance criteria are met, and the criteria verdicts are still the agent's own.
- When `base` already fails, only failed test names are compared: another new problem in the same run, such as a
  coverage threshold, is not seen.
- If tests import an installed copy of the project instead of the worktree's sources, they measure that copy.
- Changes to skills, `CLAUDE.md` or the prompt in `agent.yml` are not measured: the agent reads those files as they
  were at `base`, and `eval run` does not use `agent.yml`.
