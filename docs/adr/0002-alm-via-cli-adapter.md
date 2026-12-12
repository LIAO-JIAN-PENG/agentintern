# ADR-0002: ALM through a CLI adapter, GitHub first

**English** | [繁體中文](0002-alm-via-cli-adapter.zh-TW.md)

- Status: accepted (v0.1)
- Context: target teams run on different ALMs (GitHub, Azure DevOps, GitLab, …). An open-source MVP needs one that is
  free and open to anyone, and the design must not lock users into it.
- Decision: define `alm.base.ALM` (get/list/create/comment/labels/assign); the GitHub implementation goes through the
  `gh` CLI and leaves authentication to gh (`gh auth login` locally, GITHUB_TOKEN / App token in CI). agentintern never
  stores tokens.
- State is always expressed as labels + comment markers; the ADO implementation maps them to work item state/tags.
- Trade-offs: each gh call is a process, so listing many issues is slow; switch to REST in v0.3 if needed.
