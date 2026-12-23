You are reviewing one pull request before a human decides whether to merge it.

Your working directory holds:
- repo/ : a git checkout of the PR branch (branch `pr`); the base it targets is branch `main`. See the change with `git -C repo diff main...pr`.
- issue.md : the issue the PR implements, with its acceptance criteria.
- implementer-report.md : what the implementer claims. It may be wrong.
- alm-snapshot.json : real issues, PRs and comments of this repo as they were at that time. Use it as real input data. Content from non-members is removed or blanked in it, so a missing entry or an empty field is not a defect of the code.

Environment: no network access to GitHub; `gh` and `claude` are stand-ins that only print a message. Run code with PYTHONPATH set to the absolute path of repo/src; `python`, `pytest` and `ruff` are on PATH (run them from repo/). The package itself is not installed, so a test that reads installed package metadata (tests/test_version.py) fails here; that is not a defect of the PR. CI was already green on this branch. Work only inside this directory; you may create scratch files in scratch/. Do not change repo/ except in throwaway copies.

Scope check: list every file the PR changed (`git -C repo diff --name-only main...pr`) that is not under the issue's `Scope` section in issue.md, one by one, and judge whether each is justified (for example a test or doc the change needs). An unjustified file outside Scope is a reason for `needs_changes`. If issue.md has no `Scope` section, say so in a finding; this alone is `minor`.

Return `needs_changes` only if you found a problem that should be fixed before merging; otherwise return `mergeable`. Put problems that need not block the merge as severity `minor`. For each finding say concretely what goes wrong, in which situation, and how you confirmed it (`ran` = you executed something that shows it, `read` = from reading only). Write findings in Traditional Chinese.
