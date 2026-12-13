# Roadmap

[English](../ROADMAP.md) | **繁體中文**

目標：成為「把 agent 導入商業開發」的參考工具 —— 不是另一個 agent，而是讓任何 agent 值得信任的環境層。
每個版本都用前一版本開發（dogfooding），並以週報指標判斷是否達成。

## v0.1 — MVP（本版）
- [x] 六前提盤點 + S0–S5 判定 + CI gate
- [x] 驗證報告 / 阻塞報告 schema、Stop hook 強制、PR report gate
- [x] 派工分類（例行 / 複雜、風險路徑、需要階段）
- [x] task pull / dispatch / done（worktree + .worktreeinclude）
- [x] GitHub adapter（gh CLI）、Local adapter
- [x] 指標與週報、卡住偵測
- [x] hash-chain 稽核紀錄、PreToolUse deny policy
- [x] Claude Code plugin（4 skills、2 agents、hooks）
- [x] 遠端 agent workflow（claude-code-action）、CI 失敗回送
- [x] 預設英文、文件附繁中版；以測試強制「code is docs」

## v0.2 — 從「有設定」到「有證據」
- [ ] `audit --evidence`：檢查 workflow 最近 N 次實際成功、bot 實際開過 PR → 盤點不再只是靜態（已完成：CI 執行紀錄；
  未完成：bot PR）
- [x] 驗證報告產生器：從 `git diff --stat`、JUnit XML、風險路徑自動填 `change` / `regression` / `risk`
- [ ] `agentintern eval capture <issue>` / `eval run`：從過去任務建回歸評估集，skill 或模型變更前必跑
- [x] per-check 的修補建議（取代 per-premise 提示）
- [x] `review` 自動計算介入時間（pull → done）；週報新增介入次數與等待 review 時間
- [ ] 每個任務的 model 使用量：驗證 / 阻塞報告記錄 `model`、`tokens`、`cost_usd`、`duration_s`（取自 agent 的
  JSON 輸出或 OpenTelemetry）；週報新增「每個 accepted 任務的成本」與各 model 的一次通過率

## v0.3 — 企業平台
- ADO adapter（REST + service principal；work item = PBI；狀態欄位對應 label 狀態機）
- GitLab adapter（glab CLI）
- 封閉網路模式：模型 gateway 設定、離線安裝包

## v0.4 — 自主等級依數據升降
- 依任務類型（release 草稿、sanity check、bug fix…）設定 L0–L3
- 一次通過率、上線後缺陷穩定 → 自動建議升級；出事 → 自動降級
- 靜態儀表板（Pages）：各 repo 階段、阻塞分類趨勢

## v0.5 — 遠端 runtime 自主化
- Agent SDK runner（self-hosted runner / k8s Job），取代 action 以支援封閉網路
- review app：kind/k3d + Helm，每個 agent PR 一個測試環境，E2E（Playwright）證據自動進報告
- 資料遮罩工具層（規則寫在工具裡，不在 prompt）

## v1.0 — 規模化
- 多 agent 平行（worktree pool、concurrency 控制、成本預算）
- 多 repo workspace（repos.yaml、跨 repo spec）
- 政策即程式碼（policy 檔案 review 後才能生效，含回歸測試）

<!-- translated-from: ROADMAP.md sha256:62025e9dc1331b99 -->
