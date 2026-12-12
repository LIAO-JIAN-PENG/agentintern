# ADR-0003：報告是 JSON 契約，Markdown 只是呈現

[English](0003-reports-as-json-contract.md) | **繁體中文**

- 狀態：已採用（v0.1）
- 背景：「做不到」無法被統計；自由格式的總結無法被 CI 檢查。
- 決定：驗證報告與阻塞報告以 JSON 存放（`.agentintern/out/*.json`），由 `reports.validate` 檢查；
  貼到 issue/PR 時 render 成 Markdown，並附 machine-readable marker 供指標計算。
- 強制點有三層：Stop hook（agent 結束前）、PR report gate（CI）、`report post`（寫入 ALM 前）。
- 欄位值使用英文識別字（`category`：knowledge/environment/verification/permission/feedback/requirement；
  `risk`：low/medium/high）。`category` 也接受繁中名稱並正規化為英文。
