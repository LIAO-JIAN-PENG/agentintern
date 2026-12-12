# ADR-0002：ALM 透過 CLI adapter，先 GitHub

[English](0002-alm-via-cli-adapter.md) | **繁體中文**

- 狀態：已採用（v0.1）
- 背景：目標團隊使用的 ALM 各不相同（GitHub、Azure DevOps、GitLab…）。開源 MVP 需要一個免費、人人可用的平台起步，
  同時設計上不能把使用者綁死在單一平台。
- 決定：定義 `alm.base.ALM`（get/list/create/comment/labels/assign）；GitHub 實作透過 `gh` CLI，
  認證交給 gh（本機 `gh auth login`、CI 用 GITHUB_TOKEN / App token），agentintern 不保存 token。
- 狀態一律用 label + comment marker 表達，ADO 實作時對應到 work item state/tag。
- 取捨：gh CLI 每次呼叫是一個 process，list 大量 issue 時較慢；v0.3 視需要改為 REST。
