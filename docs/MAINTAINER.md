# Maintainer guide

**English** | [繁體中文](zh-tw/MAINTAINER.md)

How the maintainer changes the repo by hand, inspects what is live, and tunes auto-dispatch.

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
