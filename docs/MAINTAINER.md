# Maintainer guide

**English** | [繁體中文](zh-tw/MAINTAINER.md)

How the maintainer changes the repo by hand, inspects what is live, and tunes auto-dispatch — and how to
[install agentintern into another repository](#installing-agentintern-in-another-repository).

## Making a change by hand

Agent work lives on `agent/<issue>-<slug>` branches. Human work does not, and that is the point: a branch whose name
does not start with `agent/` needs **no verify report**, so the report gate does not apply to it. CI and review still do.

Two ways to do it:

1. **On GitHub**: edit the file in the web UI and choose "Create a new branch and start a pull request".
   Good for small fixes such as a typo or a doc tweak.
2. **In a separate worktree**, so your main checkout and any running agent session stay untouched:

   ```bash
   git fetch origin
   git worktree add ../agentintern-fix -b fix/short-name origin/main
   cd ../agentintern-fix
   # edit, test, commit, push, open a PR
   git worktree remove ../agentintern-fix   # when merged
   ```

Branch from `origin/main`, one PR per change, and keep commit messages referencing the issue (`#12`).

## Looking at what is live

`main` is what the agents and CI run against; a release tag is a snapshot that may be behind `main`. To see current
`main` without disturbing your working branch, keep a detached worktree that tracks `origin/main`:

```bash
git fetch origin
git worktree add --detach ../agentintern-live origin/main
```

Update it whenever you want to look again:

```bash
git -C ../agentintern-live fetch origin
git -C ../agentintern-live checkout --detach origin/main
```

To fix something you found there, start a branch from that same commit, then push it and open a PR:

```bash
cd ../agentintern-live
git switch -c fix/short-name
```

(`git switch --detach origin/main` returns it to tracking afterwards.)

**Release tag vs `main`**: a tag such as `v0.1.0` (see the Releases page) is frozen at the commit that was released.
`main` keeps moving as PRs merge. To inspect a release, `git worktree add --detach ../agentintern-v0.1.0 v0.1.0`.

## Tuning auto-dispatch

Both knobs live in the `[dispatch]` table of `.agentintern/config.toml`:

```toml
[dispatch]
auto_risk = ["low"]   # risk levels dispatched automatically; [] turns auto-dispatch off
wip_limit = 4         # stop dispatching while this many issues are in progress
```

- `auto_risk`: a subset of `low`, `medium`, `high`. Only routine issues within this set are labelled `agent-ready`.
- `wip_limit`: a positive integer. Dispatching stops once WIP reaches it.

**When it takes effect**: `ops.yml` runs `agentintern auto-dispatch` every two hours on the default branch, so a change
applies on the first run after it is merged to `main`. Nothing happens on a branch or in an open PR. To preview
locally, run `agentintern auto-dispatch --dry-run`.

## Installing agentintern in another repository

The steps run in order. Each ends with **Check**: what you should see before going on. **(untested)** marks a step that
has not been run for real. `init`, `audit`, `classify`, `labels sync`, `task pull` and `task done` were tried on a
scratch repository with the local task store instead of GitHub. The three workflows have since run on GitHub, for a
small pnpm project in a trial repository, on an x86_64 runner; not every step below was followed as written, so the marks
stay. The local store was `provider = "local"` under `[alm]` in `.agentintern/config.toml`, for trying only: a real
install keeps `github`.

Write down every difficulty as you meet it: see [Difficulties during an install](PILOT.md#difficulties-during-an-install).

You need `git`, the `gh` CLI signed in to your account, Python 3.11 or newer, the Claude Code CLI (`claude`), admin
rights on the target and, for a repository without tests, Docker.

### 1. Get the CLI and the templates

Pin one commit of agentintern and use it for the CLI, the templates and the workflows:

```bash
SHA=$(gh api repos/LIAO-JIAN-PENG/agentintern/commits/main --jq .sha)
AI="$HOME/agentintern-src"
git clone https://github.com/LIAO-JIAN-PENG/agentintern "$AI"
git -C "$AI" checkout --detach "$SHA"
python3 -m venv "$AI/.venv"
"$AI/.venv/bin/pip" install "$AI"
export PATH="$AI/.venv/bin:$PATH"
```

**Check**: `agentintern --version` prints a version and `echo $SHA` prints 40 characters. Keep the SHA.

### 2. Make a private copy and stop workflows that publish (untested)

Skip this when you install into your own repository. To try agentintern on somebody else's project, work on a private
copy, not a fork, so that nothing can reach upstream by mistake.

```bash
git clone https://github.com/OWNER/NAME NAME-trial
cd NAME-trial
gh repo create YOU/NAME-trial --private
git remote set-url origin https://github.com/YOU/NAME-trial.git
```

Before the first push, delete the workflows that publish or deploy something, or close and lock issues. Keep the CI that
tests pull requests as it is. Run `git rm` for every workflow of that kind (`publish.yml` is one example). Pushing
workflow files over HTTPS needs the `workflow` scope. Push the default branch only: other branches and tags still hold
the old workflows.

```bash
git rm .github/workflows/publish.yml
git commit -m "Remove publishing workflows from the trial copy"
gh auth refresh -h github.com -s workflow
git push -u origin HEAD
```

**Check**: `gh repo view YOU/NAME-trial --json visibility,isFork` shows `PRIVATE` and `false`, and
`gh workflow list -R YOU/NAME-trial` lists only the workflows you kept.

### 3. Install the Claude GitHub App (untested)

Open <https://github.com/apps/claude> and install it on the target repository only.

**Check**: the repository's Settings → GitHub Apps lists Claude.

### 4. Add the model token (untested)

Make a token for this trial only with the first command, and paste it at the prompt of the second one, not on the
command line.

```bash
claude setup-token
gh secret set CLAUDE_CODE_OAUTH_TOKEN -R YOU/NAME-trial
```

**Check**: `gh secret list -R YOU/NAME-trial` shows `CLAUDE_CODE_OAUTH_TOKEN`.

**What is at risk.** Installing dependencies runs in a container without secrets. The project's tests and scripts do
not: the agent runs them in the job that holds the model token and a token that can write to this repository, and the
verifier runs the pull request's code in the job that holds the model token. A malicious dependency could take them.
So use a token made for the trial and revoke it afterwards, add no personal access token (leave
`AGENTINTERN_BOT_TOKEN` unset) and, for code you do not know, use a private copy.

### 5. Initialise and describe the project

In the target checkout:

```bash
agentintern init
```

**Check**: it lists `.agentintern/config.toml`, `CLAUDE.md`, `.worktreeinclude`,
`.github/ISSUE_TEMPLATE/agent-task.yml` and `.gitignore` (existing files are left alone, except that lines are added to
`.gitignore`). Then edit:

- `CLAUDE.md`: the architecture, the build, test and lint commands (the agent runs what this file says), and the default
  branch if it is not `main`. Remove the `scripts/dev-up.sh` line if you will not write that script. `audit` passes the
  knowledge checks on the unfilled template, so read the file yourself.
- `.agentintern/config.toml`: `[alm] repo = "YOU/NAME-trial"`, so that no command writes to another repository;
  `agent_login = "claude[bot]"`; and `[risk] high_paths`, the files where a change always needs a human, for example the
  sign-in code. The defaults include common dependency lockfiles but do not know your layout. A project that already
  has a `config.toml` has to add the lockfiles to `high_paths` itself, for example `"**/pnpm-lock.yaml"`.

### 6. Environment, tests and CI

`classify` calls a task routine, so that it can be dispatched, only when the repository is at stage S2 or higher (S3 for
a high-risk task or one that needs integration tests).

- A one-command environment, for example `scripts/dev-up.sh` that installs the dependencies.
- Automated tests. With none, take [Starting a repository without tests](#starting-a-repository-without-tests) first.
- A CI workflow that runs them on `pull_request`, with a `name:` no other workflow in the repository has.

Put these on a branch of their own, commit only their files, and open a pull request and merge it before going on: the
later steps need a CI run on GitHub. Pushing a workflow file over HTTPS needs the `workflow` scope (step 2).

**Check**: in a fresh clone the one command, then the test command, pass; the pull request shows the CI job and is
merged. For a project you do not know, install and test in a container: on your machine its code would run next to your
`gh` sign-in. [Starting a repository without tests](#starting-a-repository-without-tests) shows how to build one and what
to keep out of it (untested).

### 7. Permissions and hooks (untested)

Start from agentintern's own settings, which carry both hooks. If the repository already has
`.claude/settings.json`, merge the two instead of copying over it.

```bash
mkdir -p .claude
cp "$AI/.claude/settings.json" .claude/settings.json
```

Keep `hooks` as it is. In `permissions.allow` replace the `pytest`, `ruff` and `pip` entries with the project's test and
lint commands, and in `permissions.deny` put the default branch in place of `main`. The hooks' own deny list is
`[policy] deny_bash` in `.agentintern/config.toml`; by default it only stops force pushes.

**Check**: start `claude` in the repository with `agentintern` on `PATH` and have it run `echo hooks-check-1530`, with
the time of day at the end so that the string is new each time. Then
`grep hooks-check-1530 .agentintern/audit/actions.jsonl` prints a line, and `agentintern log verify` passes. A line count
alone proves nothing, because other sessions can write into the same log. No line means the hooks did not run.

### 8. Labels

```bash
agentintern labels sync
```

**Check**: it prints `✔ 17 labels synced`, and `gh label list -R YOU/NAME-trial` shows `agent-ready` (the GitHub side is
untested).

### 9. The three workflows (untested)

This copies `agent.yml`, `verifier.yml` and `report-gate.yml`:

```bash
mkdir -p .github/workflows
cp "$AI"/templates/workflows/*.yml .github/workflows/
```

If the repository already has a file or a workflow `name:` called `agent`, `verifier` or `report-gate`, rename theirs or
the copy first (the verifier waits for the name `report-gate`). The top of each template says what its values mean.

| Value | In | How to decide |
|---|---|---|
| `__FILL_AGENTINTERN_SHA__` | all three | the SHA from step 1 |
| `__FILL_CI_WORKFLOW__` | verifier | the `name:` of the CI workflow from step 6 |
| `__FILL_TEST_JOB__` | verifier | the job in it that runs the tests, as GitHub shows it (`test (24)` for one leg of a matrix): `gh run view RUN_ID --json jobs --jq '.jobs[].name'` |
| `__FILL_SETUP_ACTION__` | agent, verifier | the action your CI uses for the runtime, for example `actions/setup-node@v4` |
| `__FILL_SETUP_WITH__` | agent, verifier | its inputs, for example `{ node-version: "24" }`, written out: `node-version-file` and `cache` do not work here |
| `__FILL_INSTALL_IMAGE__` | agent, verifier | a container image with the same runtime, for example `node:24` |
| `__FILL_INSTALL_COMMAND__` | agent, verifier | see below |

The install command may not change tracked files or leave new files that are not ignored; the run stops if it does.
`node_modules/` therefore has to be in `.gitignore`.

| Project has | Install command |
|---|---|
| `package-lock.json` | `npm ci --ignore-scripts` |
| `pnpm-lock.yaml` | `corepack pnpm install --frozen-lockfile --ignore-scripts --store-dir /tmp/pnpm-store`, plus the two additions below |
| no lockfile | `npm install --ignore-scripts --no-package-lock` (without the flag the install writes a lockfile) |

A Python `.venv` built in the container does not work on the runner, so the templates do not yet suit a Python project
with dependencies.

With pnpm, add one step to `agent.yml` after "Set up the project's runtime", and one to `verifier.yml` before the pull
request is checked out. The action is pinned to the commit its `v4` tag pointed to when this was written. Give `version`
exactly what follows `pnpm@` in the `packageManager` field of `package.json`: from reading the action's source, it stops
when the two differ (unconfirmed, not run). When there is no `packageManager` field, give the pnpm version the project
uses and put the same one into the install command, `corepack pnpm@X.Y.Z install …`; otherwise Corepack picks a version
of its own (seen in `node:24`).

```yaml
      - uses: pnpm/action-setup@b906affcce14559ad1aafd4ab0e942779e9f58b1 # v4
        if: steps.classify.outputs.routine == 'true'   # in verifier.yml: steps.pr.outputs.number
        with: { version: "X.Y.Z" }
```

The other addition is `pnpm_config_store_dir: /tmp/pnpm-store` in the `env` of the `run` job of `agent.yml`, so that the
whole run uses one pnpm store. Without it, `pnpm add` after the install stopped with `ERR_PNPM_UNEXPECTED_STORE`, also
after running `pnpm install` first.

The store has to be outside the repository, hence `--store-dir` in the table's install command: without it, the install
steps of both `agent.yml` and `verifier.yml` stopped with

```text
The install changed files that are not ignored:
?? .pnpm-store/
```

Both errors were seen with pnpm 11.1.1 in `node:24` under Docker Desktop on arm64, with a second container standing in
for the runner for `pnpm add`. On a GitHub runner (x86_64), the install steps of both workflows have run with the two
settings in place. Not tried: `pnpm add` by the agent there, so also whether its commands see the variable, and other
pnpm versions, which may not read this variable name.

**Check**: `grep -v '^ *#' .github/workflows/{agent,verifier,report-gate}.yml | grep __FILL_` prints nothing.

### 10. Tell the verifier how to run the tests (untested)

Write `.agentintern/verifier-environment.md`, one short paragraph in English that replaces the description of
agentintern's own environment. Without this file on the default branch the verifier stops. Say which command runs the
tests from `repo/`, what is already installed, and which failures come from the environment and not from the change. For
example:

```markdown
Run the tests from repo/ with `npm test`; the dependencies are already in repo/node_modules. No database is running, so
a test that needs one fails here; that is not a defect of the PR.
```

**Check**: the test command the paragraph names, run at the root of a fresh clone with the dependencies installed, does
what the paragraph says. While there are no tests yet, it fails. As in step 6, use a container for a project you do not
know.

### 11. Commit to the default branch

Review the three workflows line by line, commit what steps 5 to 10 have not merged yet and push it to the default
branch.

**Check**: `agentintern audit --min-stage S2` exits 0, and `git show origin/HEAD:.agentintern/verifier-environment.md`
prints your paragraph.

### 12. Make `report-gate` required (untested)

Until you do, `report-gate` only advises: a pull request without a report can still be merged. In Settings → Branches
(or Rules), require the status check `report-gate` on the default branch; branches that do not start with `agent/` skip
the job and are not blocked. Whether your plan offers required checks on a private repository is unconfirmed.

**Check**: a pull request from an `agent/` branch without a report cannot be merged.

### 13. Dispatch the first task (untested)

Write an issue with the *Agent task* form (acceptance criteria that can be checked automatically, and a line
`Type: bug | feature | docs | ci`). For somebody else's project, rewrite the upstream issue in your own words instead of
pasting it, so that no instruction comes along.

To try the wording before you open the issue, save it to a file and run `agentintern classify --file task.md`, which
reads nothing from GitHub. The file is Markdown: a `Type:` line, then the acceptance criteria and, if you like, the paths
to change, each as a list under its heading:

```markdown
Type: feature

## Acceptance criteria

- `npm test` passes

## Scope

- src/parse.js
```

`1` stands for the issue's number. `classify` must say routine before you add the label.

```bash
agentintern classify 1
gh issue edit 1 -R YOU/NAME-trial --add-label agent-ready
```

If `classify` says complex, its reasons say what to change.

**Check**: an `agent` run starts; it opens a pull request from `agent/1-…`; CI and `report-gate` pass; the verifier
comments its opinion; a usage comment appears on the issue. The opinion is advice: read the change yourself, then
`agentintern review accept 1`, or `agentintern review rework 1 --reason "…"`.

- `review rework` adds `agent-ready` again, so the remote agent runs again by itself and uses model quota again. Name the
  pull request in the reason, for example `PR #2`: in the one run tried, the agent found the existing pull request from
  that. What it does without the number has not been tried.
- The verifier reviews a commit once. To ask again, delete its artifact `opinion-<commit SHA>` and re-run either check.
- If only its comment job failed, use **Re-run failed jobs**: re-running all jobs finds the artifact and skips the
  commit.

### 14. When the trial ends (untested)

Revoke the trial token in your Claude account settings (where exactly is unconfirmed), delete the secret
(`gh secret delete CLAUDE_CODE_OAUTH_TOKEN -R YOU/NAME-trial`, which alone does not revoke it) and uninstall the App.

**Check**: with the old token the call below fails. Run the first command on its own and paste the old token.

```bash
read -rs CLAUDE_CODE_OAUTH_TOKEN && export CLAUDE_CODE_OAUTH_TOKEN
```

```bash
claude -p hi
unset CLAUDE_CODE_OAUTH_TOKEN
```

## Starting a repository without tests

Such a repository stays below S2, so `classify` calls every task complex. Do not lower the bar: a person brings the
first test in, with the agent in a container. The person runs `task pull`, commit, push and the pull request outside the
container; no personal `gh` sign-in goes in. **The container part is untested.** `task pull`, `task done` and reading
git with a read-only `.git` were tried on the same paths without a container. A VM works too, under the same rules;
the commands below are for a container.

1. Do steps 1 to 11, and write the CI workflow yourself first. Run the test command so that it fails while there is no
   test (`npm test`, without `--if-present`). `task pull` branches from the default branch on GitHub, so everything has
   to be pushed there. CI is red on step 6's pull request (merge it all the same) and on the default branch, and step
   11's `audit` check fails, until the first test is merged.

**Check** (the GitHub side is untested): `gh workflow list -R YOU/NAME-trial` lists your CI workflow, `agent`,
`report-gate` and `verifier`; the CI job on step 6's pull request failed; and in a fresh clone of the default branch
`npm test` fails.

2. Write one issue for the first test. Acceptance criteria: the test command passes on a fresh checkout; the tests use
   the runtime's own runner (`node:test`) and add no dependency; only the test folder, the test script in `package.json`
   and the environment script change; no product code changes. Only if the project cannot be tested without another
   framework, also allow `devDependencies` in `package.json` and the lockfile.

**Check**: `agentintern classify 1` (`1` is the issue's number) says complex, with
`Required stage: S2; repo is at: S1` (`Required stage: S3` when Scope lists a lockfile). That is expected here: do not
add the `agent-ready` label.

3. Build an image with the project's runtime, agentintern, Claude Code and the two report skills. For Node, save this as
   `Dockerfile` in an empty folder:

```dockerfile
FROM node:24
ARG AGENTINTERN_SHA
RUN apt-get update && apt-get install -y python3-venv
RUN git init -q /opt/src \
 && git -C /opt/src fetch -q --depth 1 https://github.com/LIAO-JIAN-PENG/agentintern "$AGENTINTERN_SHA" \
 && git -C /opt/src checkout -q FETCH_HEAD \
 && python3 -m venv /opt/agentintern && /opt/agentintern/bin/pip install -q /opt/src \
 && mkdir -p /opt/skills-plugin/skills \
 && cp -R /opt/src/plugin/.claude-plugin /opt/skills-plugin/ \
 && cp -R /opt/src/plugin/skills/verify-report /opt/src/plugin/skills/blocked-report /opt/skills-plugin/skills/
RUN npm install -g @anthropic-ai/claude-code
ENV PATH=/opt/agentintern/bin:$PATH
```

```bash
docker build --build-arg AGENTINTERN_SHA="$SHA" -t agentintern-task path/to/that/folder
```

**Check** (untested): the build ends without an error, and the command below prints two versions and then
`blocked-report` and `verify-report`.

```bash
docker run --rm agentintern-task sh -c 'agentintern --version && claude --version && ls /opt/skills-plugin/skills'
```

4. `init` writes a `.worktreeinclude` that names `.env` and `.env.local`, and `task pull` copies the files it names into
   the worktree, which the container can read. Delete those two lines, or make sure the files hold no real secret, and
   see that `.gitignore` lists both, which `init` does not add. Then take the task in the main checkout. `--base` is the
   default branch.

```bash
N=1
agentintern task pull $N --base master
REPO=$PWD
TASK="$REPO/.agentintern/tasks/$N"
```

**Check**: it prints `copied local files: none` and the worktree path, and the issue gets the label
`agent:human-takeover`. If it names a file instead, delete that file from the worktree before going on.

5. Start the container. Mount only the worktree, writable, and the task's `history.md`, read-only, not the whole task
   folder. The worktree's `.git` is a file that names `$REPO/.git/worktrees/…` by absolute path, so the main `.git` is
   mounted at that same path, or git history cannot be read. Both are read-only: whatever runs inside must not be able
   to change what the `git` you run outside reads or executes. Mount nothing from your home folder. Run the first
   command on its own and paste the trial token from step 4, never your everyday sign-in; step 7 takes it out of your
   shell once you have left the container.

```bash
read -rs CLAUDE_CODE_OAUTH_TOKEN && export CLAUDE_CODE_OAUTH_TOKEN
```

```bash
docker run --rm -it --user "$(id -u):$(id -g)" -e HOME=/tmp \
  -e CLAUDE_CODE_OAUTH_TOKEN -e AGENTINTERN_REQUIRE_REPORT=1 -e AGENTINTERN_TASK=$N \
  -w "$TASK/worktree" \
  -v "$TASK/worktree:$TASK/worktree" \
  -v "$TASK/history.md:$TASK/history.md:ro" \
  -v "$REPO/.git:$REPO/.git:ro" \
  -v "$TASK/worktree/.git:$TASK/worktree/.git:ro" \
  -v "$TASK/worktree/.claude:$TASK/worktree/.claude:ro" \
  agentintern-task bash
```

**Check** inside: `git log --oneline -1` prints a commit;
`touch "$(git rev-parse --git-common-dir)/probe" .git ../history.md` fails for all three with `Read-only file system`;
and `gh` is not found.

6. Inside, run `claude --plugin-dir /opt/skills-plugin` and ask it to do the task in `../history.md`, to follow the
   verify-report skill and to stop after writing `.agentintern/out/verify.json`: it can neither commit, push nor post.
   Tell it that `change` therefore comes from the uncommitted worktree and not from the skill's `<base>...HEAD` diff,
   which is empty here: the files from `git status --short --untracked-files=all`, the lines from `git diff --stat HEAD`
   plus every line of each new file. Stay and watch. Then break two or three behaviours by hand, confirm that the tests
   fail, and undo the breaks.

**Check** inside: `agentintern log verify` reports more than 0 lines, and
`agentintern report validate .agentintern/out/verify.json` passes.

7. Leave the container with `exit`, then take the trial token out of your shell:

```bash
unset CLAUDE_CODE_OAUTH_TOKEN
```

Outside, read every line of the diff and do not install or run the project there. `master` again stands for the
   default branch. `git status` must list only what step 2 allows. Commit and push with the repository's git hooks off,
   so that no hook runs files of the worktree outside the container.

```bash
W="$TASK/worktree"
REPORT="$W/.agentintern/out/verify.json"
git -C "$W" status
git -C "$W" add -A
git -C "$W" -c core.hooksPath=/dev/null commit -m "Add the first tests (#$N)"
git -C "$W" diff --shortstat origin/master...HEAD
git -C "$W" -c core.hooksPath=/dev/null push -u origin HEAD
{ echo "Closes #$N"; echo; echo '```json verify-report'; cat "$REPORT"; echo; echo '```'; } > "$TASK/pr-body.md"
```

The `--shortstat` line must agree with `change` in the report. Read `$TASK/pr-body.md`: the next commands make it
public.

```bash
gh pr create -R YOU/NAME-trial --base master --head "$(git -C "$W" branch --show-current)" \
  --title "Add the first tests (#$N)" --body-file "$TASK/pr-body.md"
agentintern -C "$REPO" report post "$REPORT"
agentintern -C "$REPO" task done $N
```

**Check** (the GitHub side is untested): the pull request shows CI and `report-gate` green and the verifier's comment;
`task done` prints the handoff file and removes the worktree. Note in the pull request which behaviours you broke.

After the merge, run `git pull` in the main checkout; `agentintern audit --min-stage S2` then exits 0. Continue with
step 12.
