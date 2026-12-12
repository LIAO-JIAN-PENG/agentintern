# ADR-0007: Configurable output language, English machine contract

**English** | [繁體中文](0007-output-language.zh-TW.md)

- Status: accepted (v0.1)
- Context: teams that review agent work in another language had to read every report, audit and comment in English.
  The output comes from two places — text the code renders, and prose the agent writes — and some of it is parsed by
  machines (metrics, the CI report gate).
- Decision:
  - Text the code renders comes from message catalogs in `i18n/` (`en`, `zh-TW`), chosen by the resolved language:
    `--language` > `AGENTINTERN_LANGUAGE` > `[project] language` > `en`. A missing key falls back to `en`; a test keeps
    the catalogs' keys and placeholders identical.
  - Prose the agent writes follows the same setting: every skill and agent tells it to run `agentintern language` and
    write human-readable text in that language; `audit --agent` puts it in the prompt.
  - The machine contract never changes language: markers, JSON keys, enum values, labels, branch names. Acceptance
    criteria are quoted verbatim.
  - CLI status lines and errors on the terminal stay English for now.
- Consequences: one setting switches a whole repo, local and remote agents alike, without touching metrics or gates.
  Adding a language is one catalog module plus one entry in `i18n.CATALOGS`.
