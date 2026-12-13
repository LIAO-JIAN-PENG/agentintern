# ADR-0009: zh-TW issues, PRs and commits; checked doc translations

- Status: accepted
- Context: one maintainer develops the project and works in Traditional Chinese; writing every issue, PR and commit in
  English slows them down. Docs are mostly edited by agents and still need both languages, but nothing stopped one
  version from falling behind the other.
- Decision:
  - Issues, PRs, comments and commit messages are written in zh-TW. Code and the product itself stay English.
  - Docs stay as ADR-0005 and ADR-0008 set them: English source, zh-TW translation, ADRs English only.
  - The translation of `dir/X.md` moves from `dir/X.zh-TW.md` into one tree, `docs/zh-tw/`, which mirrors the repo path (a leading `docs/` is
    dropped): `docs/X.md` → `docs/zh-tw/X.md`, `evals/README.md` → `docs/zh-tw/evals/README.md`. English paths stay, so existing links
    keep working. Links inside a translation point to translations.
  - Each translation ends with a hash of the English text it was translated from. `tests/test_docs_sync.py` fails when
    the hash, the heading outline or the number of code blocks no longer matches.
- Consequences: any edit to an English doc, typos included, requires touching its translation. The hash proves that
  someone re-stamped the translation, not that it is correct; review still has to read it. Rejected: a git-diff check
  (needs history that CI's shallow checkout lacks) and a Claude Code hook (does not run in CI or for human edits).
