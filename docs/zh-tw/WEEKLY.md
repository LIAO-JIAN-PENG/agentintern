# 週報筆記

[English](../WEEKLY.md) | **繁體中文**

每份 `agentintern weekly` 週報的重點，手動整理，作為 intern model 是否有效的證據（[DOGFOODING.md](DOGFOODING.md)
規則 5）。最新的一週放最上面。每個漏洞在一週內變成基建 issue，或寫明為什麼不修（規則 4）。

## 2026-W51：自動派工，以及看起來比實際好的數字

2026-12-15 取得，這一週還沒結束。週報涵蓋最近 7 天，所以也包含 W50 的後段。

```
Stage         S3 → target S4 (missing: permission)

This period   dispatched 69 | accepted 62 | rework 10 | blocked 3 | in progress 1
First pass    81%
By model      claude-sonnet-5-5 100%
Blocked rate  4%
Lead time     median 0.4 h
Touches       avg 1.3 / task
Review wait   median 0.1 h
Takeover time avg 7.2 min / task
Cost/accepted $0.0999
Blocked by    environment 3
Stuck         —
```

解讀時注意：「dispatched 69」包含只分類過、還沒派工的 issue（漏洞 4）。成本與各 model 通過率只來自 #145 一個任務
（漏洞 3）。

### 有效的部分

- **多數 merge 的 PR 來自 agent。** 目前 merge 的 71 個 PR 中，38 個由 `app/claude` 開出。
- **低風險任務可以自動派工，不需要人推動。** #145 從派工、交件到記錄使用量，不到兩分鐘。
- **review 抓到測試沒抓到的問題。** #62 因為測試可能啟動真的 `claude` 被退回；#69 因為 Scope 解析讀錯真實案例被退回。
- **沒交報告的執行看得見。** 三個 blocked 任務（#52、#83、#95）都是執行結束卻沒有報告，後來都已 accept。

### 發現的漏洞

| # | 漏洞 | 證據 | 前提 | 修法 |
|---|---|---|---|---|
| 1 | 只靠設定就能升級 | 在 repo 副本填上 `alm.agent_login`，audit 就從 S3 跳到 S5 | verification | #150 |
| 2 | 改 prompt 或 skill 前，沒有要求先跑 eval | 11 個案例只有 1 個留下結果；PR #100、#135、#142 改了 agent 設定卻沒有跑 | verification | #151 |
| 3 | 週報的比率沒有標樣本數 | 成本與各 model 通過率只根據 62 個 accepted 任務中的 1 個 | feedback | #152 |
| 4 | 只分類過的 issue 被算成派出 | #150、#151 沒有派給 agent，卻算在派出數裡 | feedback | #156 |
| 5 | milestone 沒有終點 | v0.2 的 57 個 issue 中，33 個是途中發現的缺口 | requirement | #153 |
| 6 | CI 失敗從來沒有重啟 agent | PR #121 由人工修好 | feedback | #125，已 merge；還沒看到實際重試 |
| 7 | classify 不看前置條件 | #44 還在等 bot 身分，卻被判成例行 | requirement | #146 |
| 8 | claim guard 擋下持有 claim 的 teammate session | merge PR #144 時發生 | permission | #147 |

### 接下來

- 完成 [ROADMAP.md](ROADMAP.md) 的 v0.2 發版條件。
- 觀察第一次實際的 CI 重試。
- `ops` 的排程執行間隔很長：約兩天只有 5 次，`ops.yml` 設定的是每兩小時一次。由 #150 檢查。

## 2026-W50：第一次端到端的遠端執行

```
Stage         S3 → target S4 (missing: permission)
This period   dispatched 4 | accepted 3 | rework 1 | blocked 0 | in progress 0
First pass    67%
Blocked rate  0%
Lead time     median 13.0 h
Intervention  avg — min / task
```

解讀時注意：「dispatched 4」包含被 classify 退回的 #16（漏洞 4），實際只有 3。Lead time 從 issue 建立算到關閉，
包含一個晚上等 review 的時間。介入時間還沒有計算（roadmap v0.2）。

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

<!-- translated-from: WEEKLY.md sha256:50458fcb0669ae90 -->
