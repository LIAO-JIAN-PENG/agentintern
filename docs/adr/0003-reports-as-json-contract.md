# ADR-0003: Reports are a JSON contract; Markdown is only presentation

**English** | [繁體中文](0003-reports-as-json-contract.zh-TW.md)

- Status: accepted (v0.1)
- Context: "I can't" cannot be counted; free-form summaries cannot be checked by CI.
- Decision: verify and blocked reports are stored as JSON (`.agentintern/out/*.json`) and checked by `reports.validate`;
  when posted to an issue/PR they are rendered to Markdown with a machine-readable marker for metrics.
- Enforcement happens at three points: the Stop hook (before the agent stops), the PR report gate (CI), and
  `report post` (before writing to the ALM).
- Field values are English identifiers (`category`: knowledge/environment/verification/permission/feedback/requirement;
  `risk`: low/medium/high). `category` also accepts the zh-TW names and normalizes them.
