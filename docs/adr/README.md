# Architecture decision records

ADRs record *why* a hard-to-reverse decision was made. The rules as they stand today live in
[CLAUDE.md](../../CLAUDE.md) and [ARCHITECTURE](../ARCHITECTURE.md); ADRs are English only
([ADR-0008](0008-lightweight-adrs.md)).

## Index

| ADR | Decision | Status |
|---|---|---|
| [0001](0001-python-zero-dependency.md) | Python, zero runtime dependencies | accepted |
| [0002](0002-alm-via-cli-adapter.md) | ALM through a CLI adapter, GitHub first | accepted |
| [0003](0003-reports-as-json-contract.md) | Reports are a JSON contract | accepted |
| [0004](0004-static-audit-first.md) | Static audit first, agent judgment on top | accepted |
| [0005](0005-english-default-code-is-docs.md) | English by default, zh-TW docs, code is docs | accepted; partly superseded by 0008 and 0009 |
| [0006](0006-module-layout-and-extension-points.md) | Module layout and extension points | accepted |
| [0007](0007-output-language.md) | Configurable output language, English machine contract | accepted |
| [0008](0008-lightweight-adrs.md) | Lightweight ADRs, English only | accepted |
| [0009](0009-zh-tw-conversation-checked-translations.md) | zh-TW issues, PRs and commits; checked doc translations | accepted |

## When to write one

Write an ADR when the decision meets at least one of these:

- **Hard to reverse**: a runtime dependency, a language or platform, a storage format users already have on disk.
- **Changes a contract**: markers, report JSON schema, CLI commands or flags, config keys, label names, branch names.
- **Sets a rule across modules**: a layering rule, a new extension point, a do-not-touch path.

Everything else (an algorithm, a default value, a feature's internal design) goes in the PR's `## Decision` section,
which stays searchable in the PR history.

## How ADRs are managed in git

- An ADR is added in the same PR as the change it decides, so the reason and the code are reviewed and merged together.
  To discuss a decision before writing code, open a PR that adds only the ADR with `Status: proposed`.
- Take the next free number when opening the PR. If another PR merges the same number first, renumber yours before
  merging; `tests/test_adr.py` fails on a gap or a duplicate.
- An accepted ADR is never rewritten. Only its `Status:` line may change (`superseded by ADR-NNNN`, `deprecated`); a
  new decision gets a new ADR. ADRs are never deleted, so the index always shows how the rules got here.
- Every ADR has a row in the index above; the test checks it.
