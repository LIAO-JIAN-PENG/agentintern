# 週報筆記

[English](../WEEKLY.md) | **繁體中文**

每份 `agentintern weekly` 週報的重點，手動整理，作為 intern model 是否有效的證據（[DOGFOODING.md](DOGFOODING.md)
規則 5）。最新的一週放最上面。每個漏洞在一週內變成基建 issue，或寫明為什麼不修（規則 4）。

## 2026-W50：第一次端到端的遠端執行

```
Stage         S3 → target S4 (missing: permission)
This period   dispatched 4 | accepted 3 | rework 1 | blocked 0 | in progress 0
First pass    67%
Blocked rate  0%
Lead time     median 13.0 h
Touches       avg — / task
Review wait   median — h
Takeover time avg — min / task
```

解讀時注意：「dispatched 4」包含被 classify 退回的 #16（漏洞 4），實際只有 3。Lead time 從 issue 建立算到關閉，
包含一個晚上等 review 的時間。介入次數、等待 review 與接手時間當時尚未計算（roadmap v0.2）。

### 本週設定

- 遠端 agent 改用 Claude Pro 訂閱 token（`CLAUDE_CODE_OAUTH_TOKEN`）認證，model 固定為 `claude-sonnet-5-5`
  （#11，PR #12）。
- 必須先在 repo 安裝 Claude GitHub App，`claude-code-action` 才能執行。
- `scripts/seed-issues.sh` 開出四張 v0.2 種子 issue（#13–#16）。

### 有效的部分

- **第一次完整走完流程。** #13 → PR #17：classify、實作、verify report、CI 與 report gate、人工 accept。
- **classify 擋下了模糊的 spec。** #16（「as nice as the GitHub version」）被退回並附上改寫建議，符合種子 issue
  的設計。
- **rework 不用人介入就收斂。** `review rework 14` 貼回 `agent-ready`，agent 把修正推到同一個 PR（#19），
  大約一分鐘後 CI 再次通過。
- **deny policy 有效。** 用 rebase 解 #17 的衝突需要 force push，被 PreToolUse hook 擋下；改成把 `main` merge
  進 branch，不改寫歷史就解決了。

### 發現的漏洞

| # | 漏洞 | 證據 | 前提 | 修法 |
|---|---|---|---|---|
| 1 | agent 啟動前基礎設施就失敗時，任務停在 `agent:in-progress`、沒有報告，metrics 的 blocked 顯示 0% | #14、#15：GitHub App 沒裝，Claude Code 那一步失敗 | feedback | `agent.yml` 加 `if: failure()` 步驟，貼上 `agent:blocked` + `blocked:environment` |
| 2 | rework 後重新交件，`agent:rework` 留在 issue 上；metrics 會把那次 rework 算兩次（marker 留言 + label） | #14 在 accept 前同時有 `agent:review` 和 `agent:rework` | feedback | `workflow.post_report` 一併移除 `rejected` label |
| 3 | 每次執行都重新貼一次 classify 留言 | #13 上同樣的分類結果出現三次 | feedback | 依 marker 更新既有的 classify 留言，而不是新增 |
| 4 | metrics 把被 classify 退回的任務算成已派工 | #16 被算進「dispatched 4」 | feedback | `metrics._is_agent_task` 忽略唯一 marker 是 complex 分類的任務 |
| 5 | 沒有 v0.2 milestone，種子 issue 都沒掛 | milestones API 回傳空陣列 | requirement | 建立 `v0.2` milestone，掛上 #16 和 #20 |

### 下週

- 把漏洞 1–4 開成 issue；1 會動到 `.github/workflows/**`，需要人工 review。
- 改寫 #16 的驗收標準，重新 classify。
- 觀察 Pro 訂閱能不能撐一天跑超過一次 agent。

<!-- translated-from: WEEKLY.md sha256:e2a79e8cb4581fa9 -->
