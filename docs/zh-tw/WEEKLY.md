# 週報筆記

[English](../WEEKLY.md) | **繁體中文**

每份 `agentintern weekly` 週報的重點，手動整理，作為 intern model 是否有效的證據（[DOGFOODING.md](DOGFOODING.md)
規則 5）。最新的一週放最上面。每個漏洞在一週內變成基建 issue，或寫明為什麼不修（規則 4）。

## 2026-W53：第一次在別的 repo 跑通，以及大半時間在等 merge 的一週

2027-01-02（週六）取得，這一週還沒結束；週日的進展算進下一篇。

```
Stage         S5 → target S4 (missing: —)

This period   dispatched 0 | accepted 0 | rework 0 | blocked 0 | in progress 0
First pass    —
By model      —
By type       —
After accept  0 of 66 accepted tasks had a defect (observed for 14 days; across the 106 issues read, not only this period)
Blocked rate  —
Lead time     median — h
Touches       avg — / task
Review wait   median — h
Takeover time avg — min / task
Cost/accepted —
Blocked by    —
Stuck         —
Untrusted     0 records ignored
```

解讀時注意：本期的數字全空，因為這個 repo 這週沒有派任務給遠端 agent；工作由本機 agent 完成，週報看不到（W52 的漏洞 1，
還沒解決）。人工統計 2026-12-28 到
2027-01-02 01:00（UTC+8）：merge 12 個 PR，其中 6 個來自 `agent/*` 分支；完成 6 個 issue（#206、#209、#210、#221、#225、
#227）。12 個 PR 中有 9 個在 2027-01-01 merge。用 `audit --evidence` 看，階段是 S3。

### 方向

- **裝進別的 repo，第一次整條走通。** workflow 範本和安裝文件都完成了（#206–#210）。在一個私有的拋棄式 repo 上，遠端 agent
  跑了 5 次：3 個任務加 2 次退回重做，每次都交出 CI 綠的 PR。這幾次的 agent 加驗證員共約 $0.8。一個 repo 上的 3 個小任務，看不出
  通過率。
- **驗證員仍只供參考，而且抓錯能力變差。** 已知缺陷首考抓到 10/11，第二次重考只有 6/11（至少要 8），3 個新缺陷也全漏。
  維護者決定新版仍以輔助意見上線（#211）。
- **本機的 operator session 會自己找工作。** 現在可以把能反悔、只在本機、不花錢的工作派給閒置的本機 agent。merge、開
  issue、權限和花費仍由維護者決定。

### 有效的部分

- **寫安裝文件和實際試跑找出產品的 3 個錯誤，這週都修好了**：`audit` 誤讀 CI workflow（#221）、驗證員不理會專案的語言設定（#225）、
  加依賴的任務被判成低風險（#227）。
- **退回重做會留在同一個 PR。** 試跑 repo 的 2 次退回都沿用原本的 PR，理由沒寫 PR 編號時也一樣。
- **沒附報告的 PR 不會被審。** 在 PR 說明補上報告後審了一次，之後再改說明也沒有重審。試跑用的那個 PR 是手動開的；遠端 agent
  自己忘了寫報告的情況沒有試過。
- **額度重置後會自己接著做。** 這週成功 2 次（2026-12-28、2027-01-01）。但額度監看曾失準約 3 天：一直顯示每週用了 41%，
  實際到了 99%；現在每輪巡視改讀即時用量，監看本身還沒修。

### 發現的漏洞

| # | 漏洞 | 證據 | 前提 | 修法 |
|---|---|---|---|---|
| 1 | PR 等維護者時，工作跟著停 | #217 可以 merge 後等了 76.8 小時，這段時間本機 agent 都沒事做；#211 等了 11.1 小時、#218 等了 11.6 小時 | feedback | 不開 issue：2027-01-01 已改運作方式，等的時候先做不相依的工作；只過了一天，還不能判斷有沒有效 |
| 2 | 小額核准太多次 | 維護者在 2027-01-01 回覆了約 18 次，其中幾次只是為了不到 $0.20 的試跑步驟 | permission | 不開 issue：是習慣問題，不是產品缺口；改成一批試跑任務核准一次預算 |
| 3 | 加了新依賴卻沒有任何提醒 | 在試跑 repo 上，分類、agent 的報告和驗證員都直接放行，沒有提到 | permission | #227 只修好一部分：分類（Scope 有列 lockfile 時）和報告會標高風險，驗證員沒改。已經安裝的專案要自己把 lockfile 加進 `high_paths` |
| 4 | 驗證員抓到的缺陷比首考少 | 從 10/11 降到 6/11，新缺陷 0/3；拿 4 題漏掉的換回最初的指示，也沒有恢復；換更強的 model 試考到花費上限就停了，沒有結論（#211） | verification | 先不開 issue：原因不明，再考要花錢；在那之前它的意見不擋任何 merge，每次 merge 都由人決定 |

### 接下來

- 撤銷試跑 repo 的 token，並確認它真的失效。
- 準備第一個外部 repo（#154）。
- W52 留下、還沒做的：決定本機的工作要不要走派工與 accept、補登缺的 7 筆對驗證員的回覆、確認 roadmap 第 2 站是否已到站。

## 2026-W52：獨立驗證員上線，以及沒看到這週工作的週報

2026-12-27 取得，是這一週的最後一天。

```
Stage         S5 → target S4 (missing: —)

This period   dispatched 1 | accepted 1 | rework 0 | blocked 0 | in progress 0
First pass    100% (1 / 1)
By model      claude-sonnet-5-5 100% (1 / 1)
By type       unknown 100% (1 / 1)
After accept  0 of 29 accepted tasks had a defect (observed for 14 days; across the 103 issues read, not only this period)
Blocked rate  0%
Lead time     median 114.1 h
Touches       avg 1.0 / task
Review wait   median 107.8 h
Takeover time avg — min / task
Cost/accepted $0.1469 (1 / 1 accepted tasks with usage)
Blocked by    —
Stuck         —
Untrusted     0 records ignored
```

解讀時注意：這 1 個任務是 #156。這週完成的其他 issue 由維護者本機的 agent 完成，沒有走派工與 accept，所以週報看不到
（漏洞 1）。人工統計 2026-12-21 到 2026-12-27（UTC+8）：merge 26 個 PR，其中 15 個來自 `agent/*` 分支；完成 15 個
issue。Lead time 與 review wait 也只來自 #156，大部分是等人 review；一個任務看不出整體快慢。用 `audit --evidence` 看，
階段是 S3；S5 只根據設定（漏洞 3）。

### 方向

- **以獨立驗證為先。** 驗證員考試及格，現在會在 agent PR 留下只供參考的意見（#168，
  [0006](../blueprints/0006-verification-loop.md)）。
- **先有可信的紀錄，再談自動化。** 紀錄依作者採計（#188）；引用不存在測試的報告會被擋下（#191）；accept 後的問題與任務
  類型都有紀錄（#185、#199）。
- **分四站走到 v0.4**，外部 repo 實跑排在自動退回之前（[ROADMAP.md](ROADMAP.md)）。v0.2.0 已在 2026-12-22 發佈。
- **裝進別的 repo 的設計已完成**（[0009](../blueprints/0009-external-install.md)），拆成 #206–#210。

### 有效的部分

- **只讀盤點找到產品真的有錯。** 三個外部 repo 的 45 項 audit 結果有 10 項是錯的（[PILOT.md](PILOT.md)）；放在原始碼旁邊
  的測試現在找得到了（#198）。
- **超出 Scope 前先問。** agent 做 #208 時發現要改 issue Scope 以外的檔案，先提出來；issue 更新後才改程式。

### 發現的漏洞

| # | 漏洞 | 證據 | 前提 | 修法 |
|---|---|---|---|---|
| 1 | 本機 agent 做的工作不在 `weekly` 裡 | 完成的 15 個 issue 一個都沒算到（#156 在 2026-12-20 關閉，不在這 15 個裡）；其中 8 個掛 `agent:hold`、7 個沒有標籤，都沒有派工或 accept 的標籤 | feedback | 還沒開 issue：先決定本機的工作要不要走派工與 accept |
| 2 | 維護者對驗證員意見的回覆沒有跟上 | 12 個已 merge 的 PR 有意見，只登記 5 筆回覆；自動退回需要 20 筆 | feedback | 不開 issue：是習慣問題，不是產品缺口；手動補登缺的 7 筆 |
| 3 | `weekly` 的階段只根據設定 | 週報寫 S5，`audit --evidence` 是 S3 | verification | 不開 issue：#150 已加上 `--evidence`，看那個結果就是實際階段 |

### 接下來

- 完成 #206–#210，再用拋棄式 repo 試裝，之後才裝第一個外部 repo。
- 決定本機的工作要不要走派工與 accept，再為漏洞 1 開 issue，或寫明不修的原因。
- 補登缺的 7 筆回覆。
- 確認 roadmap 第 2 站是否已到站。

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

<!-- translated-from: WEEKLY.md sha256:29b6e6e5ffc938a1 -->
