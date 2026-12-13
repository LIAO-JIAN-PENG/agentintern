# ADR-0005: English by default, zh-TW docs, code is docs

- Status: accepted (v0.1); zh-TW copies of ADRs superseded by [ADR-0008](0008-lightweight-adrs.md); translation paths and English issues, PRs and commits superseded by [ADR-0009](0009-zh-tw-conversation-checked-translations.md)
- Context: agentintern targets users worldwide; the maintainer is Taiwanese and many early users read Traditional Chinese.
- Decision:
  - Everything is written in English by default: code, identifiers, CLI messages, report fields, commits, issues, PRs.
  - Human-facing docs and usage guides also ship a zh-TW version as `<name>.zh-TW.md` next to the English source of
    truth; both are updated in the same change and link to each other on the first line. Agent-facing files (CLAUDE.md,
    plugin skills/agents) and seed issues stay English only.
  - Code is docs: no comments or docstrings in `src/`; a real *why* is marked `# why:`. Enforced by
    `tests/test_no_comments.py` and ruff `ERA`.
- Consequences: premise categories and risk levels changed from Chinese to English identifiers. `Premise.parse` still
  accepts the zh-TW names, so older reports and `<!-- agentintern:blocked category=… -->` markers keep counting; existing
  `blocked:<zh category>` labels on GitHub must be recreated with `agentintern labels sync`.
  `classify` still recognizes Chinese keywords in specs, because those are input data rather than messages.
