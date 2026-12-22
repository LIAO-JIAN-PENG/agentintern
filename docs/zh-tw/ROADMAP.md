# Roadmap

[English](../ROADMAP.md) | **繁體中文**

目標：成為「把 agent 導入商業開發」的參考工具 —— 不是另一個 agent，而是讓任何 agent 值得信任的環境層。
每個版本都用前一版本開發（dogfooding），並以週報指標判斷是否達成。

## v0.1 — MVP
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

## v0.2 — 從「有設定」到「有證據」（本版）
- [x] `audit --evidence`：檢查 workflow 最近 N 次實際成功、bot 實際開過 PR → 盤點不再只是靜態（CI 執行紀錄、S4／S5 執行紀錄 #150、
  bot PR #44）
- [x] 驗證報告產生器：從 `git diff --stat`、JUnit XML、風險路徑自動填 `change` / `regression` / `risk`
- [x] `agentintern eval capture <issue>` / `eval run`：從過去任務建回歸評估集（兩個指令、11 個案例；保存結果與必要檢查
  移到 v0.4，#151）
- [x] per-check 的修補建議（取代 per-premise 提示）
- [x] `review` 自動計算介入時間（pull → done）；週報新增介入次數與等待 review 時間
- [x] 每個任務的 model 使用量：每次遠端執行都在 issue 上記錄 `model`、token 數、`cost_usd`、`duration_s`；週報新增
  「每個 accepted 任務的成本」與各 model 的一次通過率

### 發版條件
以下 issue 全部關閉後就發佈 v0.2。新缺口要符合 [DOGFOODING.md](DOGFOODING.md#規劃) 規劃第 1 條才加進來。
- #44：`audit --evidence` 檢查 bot 是否真的開過 PR
- #146：classify 會讀前置條件，還不能開始的任務不再判成例行
- #150：S4、S5 要有執行紀錄佐證
- #152：週報的成本與一次通過率標出樣本數
- #153：這份清單與新缺口的規則
- #156：週報不再把只分類過的 issue 算成派出

#151 移到 v0.4（維護者 2026-12-22 決定）：在它完成前，eval 先手動跑、結果寫在 PR，所以 v0.2 不等這個必要檢查。

## v0.3 — 企業平台
- ADO adapter（REST + service principal；work item = PBI；狀態欄位對應 label 狀態機）
- GitLab adapter（glab CLI）
- 封閉網路模式：模型 gateway 設定、離線安裝包

## v0.4 — 自主等級依數據升降
- 依任務類型（release 草稿、sanity check、bug fix…）設定 L0–L3
- 一次通過率、上線後缺陷穩定 → 自動建議升級；出事 → 自動降級
- 靜態儀表板（Pages）：各 repo 階段、阻塞分類趨勢
- #151：保存 eval 結果，改 skill、prompt 或 model 前必須有結果（從 v0.2 移來）

## v0.5 — 遠端 runtime 自主化
- Agent SDK runner（self-hosted runner / k8s Job），取代 action 以支援封閉網路
- review app：kind/k3d + Helm，每個 agent PR 一個測試環境，E2E（Playwright）證據自動進報告
- 資料遮罩工具層（規則寫在工具裡，不在 prompt）

## v1.0 — 規模化
- 多 agent 平行（worktree pool、concurrency 控制、成本預算）
- 多 repo workspace（repos.yaml、跨 repo spec）
- 政策即程式碼（policy 檔案 review 後才能生效，含回歸測試）

<!-- translated-from: ROADMAP.md sha256:d8fcc4bcad05c76b -->
