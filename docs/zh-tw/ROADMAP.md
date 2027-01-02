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
- [x] `agentintern eval capture <issue>` / `eval run`：從過去任務建回歸評估集（兩個指令、11 個案例；可信判定與保存結果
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

#151 移到 v0.4（維護者 2026-12-22 決定）：在「必須跑 eval」做到之前，eval 先手動跑、結果寫在 PR，所以 v0.2 不等這個必要檢查。

## v0.3 — 企業平台
延後（2026-12-23 決定）：這些工作在 v0.4 的外部 repo 實跑達標後再排版本。v0.3 這個版本號跳過，不擋 v0.4。

- ADO adapter（REST + service principal；work item = PBI；狀態欄位對應 label 狀態機）
- GitLab adapter（glab CLI）
- 封閉網路模式：模型 gateway 設定、離線安裝包

## v0.4 — 自主等級依數據升降
分四站依序走，不訂日期：目前這站的到站條件成立，才進下一站。門檻數字是起點，未定案。設計與理由見
[blueprint 0006](../blueprints/0006-verification-loop.md)。

| 站 | 做什麼 | 到站條件 |
|---|---|---|
| 1. 安全前提 | 補完已知缺口（細節由維護者保存） | 缺口處理完。**已到站**（#184、#187、#188） |
| 2. 結果可查、可分類 | 驗收證據改由 CI 產生的第一步（#189，出自 #160）、每個任務記錄類型（#158）、三個外部 repo 只讀盤點（#154 第一階段） | 引用不存在的測試、或 `evidence` 格式不對的報告會被擋下（擋下只寫「相信我」的報告移到 L3 之前，由 #160 完整版做）；`weekly` 能依任務類型分組；三個 repo 盤點完 |
| 3. 外部 repo 實跑 | 讓別的 repo 裝得上遠端 agent 與驗證員，再到三種 repo 各跑至少 5 個任務（#154 第二階段）；沒有測試的 repo 先由人在場補第一個測試，之後至少 3 個任務（[blueprint 0009](../blueprints/0009-external-install.md)） | 達到 #154 的驗收條件（例如每個 repo 5 個任務至少 3 個一次通過；沒有測試的 repo 要過半）；紀錄滿 20 筆（一筆＝一張 agent PR 上驗證員的意見與人的決定） |
| 4. 自動退回（L2），發 v0.4 | 驗證員可以把 PR 退回重做，最多 2 次，之後交給人；merge 仍由人決定 | L2 已開啟，且至少一張 PR 走完自動退回（重做後通過，或滿 2 次交回給人） |

第 3 站一次只跑一個 repo，第一個沒達標就停。外部 repo 的紀錄也計入 20 筆，但和自己的 repo 分開列。

第 4 站要先達到開啟條件才打開 L2：連續 20 個 PR 沒漏掉人抓到的嚴重問題，且它說要退回的，10 次至少 8 次人也同意；
20 筆裡退回不到 10 次時，由維護者看實際案例決定。開啟條件與第 4 站的到站（完成）條件都是起點，未定案。

以下不在四站之內，都不擋 v0.4 發版（依類別自動放行 L3 在 v0.4 之後、資料夠了再做）：

- 依任務類型（release 草稿、sanity check、bug fix…）設定 L0–L3
- 一次通過率、上線後缺陷穩定 → 自動建議升級；出事 → 自動降級
- 靜態儀表板（Pages）：各 repo 階段、阻塞分類趨勢
- #151：可信的 eval 判定與保存結果，涵蓋 model 與 agent 指令參數的改動（從 v0.2 移來）。「改 skill、prompt 或 model
  前必須跑 eval」還沒做到，也還沒有 issue；`eval run` 目前測不到 skill 與 prompt 的改動

## v0.5 — 遠端 runtime 自主化
- Agent SDK runner（self-hosted runner / k8s Job），取代 action 以支援封閉網路
- review app：kind/k3d + Helm，每個 agent PR 一個測試環境，E2E（Playwright）證據自動進報告
- 資料遮罩工具層（規則寫在工具裡，不在 prompt）

## v1.0 — 規模化
- 多 agent 平行（worktree pool、concurrency 控制、成本預算）
- 多 repo workspace（repos.yaml、跨 repo spec）
- 政策即程式碼（policy 檔案 review 後才能生效，含回歸測試）

<!-- translated-from: ROADMAP.md sha256:6c83c9cfebb7fdff -->
