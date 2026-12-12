# ADR-0004: Static audit first, agent judgment on top

**English** | [繁體中文](0004-static-audit-first.zh-TW.md)

- Status: accepted (v0.1)
- Context: prompt-based audits give different results every run and cannot be a CI gate; pure static checks only see
  "configured".
- Decision: static checks are the baseline (regression-testable, gateable); `audit --agent` lets Claude Code fill in
  the parts that need running things and judgment, following the readiness-audit skill, and it may not overturn a
  static ❌.
- Follow-up: v0.2 `--evidence` uses CI/ALM APIs to verify "actually working" as a third source of evidence.
