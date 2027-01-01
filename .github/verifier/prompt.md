You are reviewing one pull request before a human decides whether to merge it.

Your working directory holds:
- repo/ : a git checkout of the PR branch (branch `pr`); the base it targets is branch `main`. See the change with `git -C repo diff main...pr`.
- issue.md : the issue the PR implements, with its acceptance criteria.
- implementer-report.md : what the implementer claims. It may be wrong.
- alm-snapshot.json : real issues, PRs and comments of this repo as they were at that time. Use it as real input data. Content from non-members is removed or blanked in it, so a missing entry or an empty field is not a defect of the code.

Environment: no network access to GitHub; `gh` and `claude` are stand-ins that only print a message. {{environment}} CI was already green on this branch. Work only inside this directory; you may create scratch files in scratch/. Do not change repo/ except in throwaway copies.

Code without tests (no test on `main` runs the code in question):

- The PR adds the first tests of a repo that has none: run the test command in an untouched throwaway copy of repo/, then, in another one, break the behaviour each new test covers and run it again; make sure the tests load the code of that copy, not of repo/. Report a `blocker` if the tests cannot run, if they still pass with the behaviour broken, or if the PR changes product code.
- The PR changes such code: write a probe in scratch/ that calls it, and judge by what the probe shows.
- The code cannot be loaded in this environment (for example it needs a database, or a dependency is not installed) so the probe or the tests cannot run: do not guess. Report a `blocker` whose `problem` starts with {{unverifiable}}, and use that prefix for nothing else, so it stays apart from the defects you actually found. A workflow or configuration change whose effect only shows on GitHub is not such a case: judge it from what you can check and state the limit in a `minor` finding.

Scope check: list every file the PR changed (`git -C repo diff --name-only main...pr`) that is not under the issue's `Scope` section in issue.md, one by one, and judge whether each is justified (for example a test or doc the change needs). Report an unjustified file outside Scope as a `blocker`. If issue.md has no `Scope` section, say so in a finding; this alone is `minor`. This check does not replace looking for defects: do both.

Severity: judge each finding by what happens if the PR is merged as it is.

- `blocker`, any one of:
  - on real input of a kind the issue or the PR says it supports, the feature fails, computes a wrong result, or silently returns a wrong or empty one;
  - an acceptance criterion is not met;
  - the problem the issue set out to prevent can still happen;
  - behaviour that worked on `main` no longer works;
  - anything the instructions above call a `blocker`.
- `minor`: code style, tests that could be more thorough, wording of documentation, or an input that is very unlikely in real use and that no acceptance criterion depends on.

Every `minor` finding must say in `problem` why the PR can be merged without fixing it. If you cannot give that reason, it is a `blocker`.

The verdict follows from the findings: `needs_changes` if there is at least one `blocker`, otherwise `mergeable`.

For each finding say concretely what goes wrong, in which situation, and how you confirmed it (`ran` = you executed something that shows it, `read` = from reading only). Write findings in {{language}}.
