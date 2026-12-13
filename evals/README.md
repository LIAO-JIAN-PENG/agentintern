# Regression eval set

**English** | [繁體中文](../docs/zh-tw/evals/README.md)

Every agent task that was accepted or sent back can become an eval case: give the same spec to a new version of a
skill / prompt / model and check whether the result regressed.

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
agent quota, so start with `--case` or `--limit` and use `--all` only before a skill / prompt / model change ships.

Each case gets a temporary git worktree at its `base` commit; the agent command runs there with the `## Spec` and an
instruction to write `.agentintern/out/verify.json` (done) or `.agentintern/out/blocked.json` (cannot finish). The
worktree is removed afterwards, whether the run passed or not. The command comes from `.agentintern/config.toml`:

```toml
[eval]
agent_command = 'claude --disallowedTools "Bash(gh:*),Bash(git push:*),Bash(agentintern report post:*)" -p --permission-mode acceptEdits --model claude-sonnet-5-5 --output-format json'  # the prompt is appended as the last argument
timeout_minutes = 30                                        # an agent running longer is terminated (default 30)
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

A case passes when: `accepted` / `rework` — a valid verify report in which every `## Expected` criterion has a
matching criterion with status `pass`; `blocked` — a valid blocked report whose `category` equals `expected_category`.
A missing or schema-invalid report fails. One line per case is printed (case, outcome, pass / fail, reason), the
results are written to `.agentintern/out/eval-run.json`, and the exit code is 1 if any case failed.
