# ADR-0008: Lightweight ADRs, English only

- Status: accepted (v0.1); English only superseded by [ADR-0009](0009-zh-tw-repo-language.md)
- Context: seven ADRs were written in the first day, two of them restating CLAUDE.md and one recording a single
  feature's design. Each ADR also had a zh-TW copy, so every decision cost two files to write and keep in sync. ADRs
  were turning into a changelog that nobody re-reads.
- Decision:
  - An ADR is written only when a decision is hard to reverse, changes a contract (markers, report schema, CLI
    interface, config keys, labels), or sets a rule that spans modules. Anything else is recorded in the PR's
    `## Decision` section. The bar and the index live in [README.md](README.md).
  - ADRs are English only. The zh-TW copies are removed; ADR-0005 still applies to every other human-facing doc.
  - CLAUDE.md holds the current rules; an ADR holds why. An accepted ADR is not rewritten: only its `Status:` line may
    change, and a changed decision is a new ADR that supersedes the old one.
  - `tests/test_adr.py` enforces sequential numbers, a `Status:` line, English only and a complete index.
- Consequences: fewer, longer-lived ADRs; the zh-TW reader loses the ADR translations but keeps the zh-TW ARCHITECTURE
  and DOGFOODING docs, which describe the same rules as they stand today.
