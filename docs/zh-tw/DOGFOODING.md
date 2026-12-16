# Dogfooding：用 agentintern 開發 agentintern

[English](../DOGFOODING.md) | **繁體中文**

目標不是「示範」，而是**證明實習生模型可行**：這個 repo 的每一個新功能，都要走自己定義的流程，
並且用自己的指標回報結果。如果 agentintern 不能讓自己的開發變快、變可信，它就不該被推給別人。

## 規則

1. 所有新功能都從 issue 開始（`.github/ISSUE_TEMPLATE/agent-task.yml`，驗收條件必填）。
2. 先 `agentintern classify`：例行 → 標 `agent-ready` 交給遠端 agent；複雜 → 本地 `task pull` 拆解。設定了
   `[dispatch] auto_risk`（例如 `["low"]`）時，由 `ops.yml` 代為派工：每兩小時以及每次有 issue 關閉時執行
   `agentintern auto-dispatch`，重新分類還沒進流程的 open issue，把 owner、member 或 collaborator 開的、風險在允許範圍內的例行 issue 派給 agent，直到 WIP
   達到 `wip_limit`。review 與 merge 仍由人決定。
3. agent 不准只說做不到：沒有報告，Stop hook 擋、CI report gate 擋。
4. 每個阻塞報告的分類，都要在一週內變成一張基建 issue（或說明為什麼不修）。
5. 每週一 `ops.yml` 產出週報；`docs/WEEKLY.md` 手動留存重點，作為「這套方法有沒有用」的證據。
6. CI gate：`agentintern audit --min-stage S2`。升級後提高 `min_stage`，只升不降。

## 規劃

做什麼由 roadmap 決定；PR 是關閉一張 issue 的最小單位，不是工作量的單位。

1. **每個 roadmap 版本一個 milestone**（`v0.2`、`v0.3`…）。只有屬於當前 milestone 的 issue 才開工。roadmap 以外的
   想法標 `icebox`，每週檢視一次：升級進 milestone，或附上理由關閉。途中發現的缺口，預設不進當前
   milestone：只有會讓這個版本的功能給出錯誤結果，或讓 agent 無法交付的缺口才加入，並寫進 roadmap 該版本的發版條件。
   其他缺口放到下一個 milestone，或標 `icebox`。
2. **WIP limit。** 處於 `agent:in-progress` 或 `agent:human-takeover` 的 issue，同時最多 `[dispatch] wip_limit` 張
   （`.agentintern/config.toml`）。完成或 blocked 一張，才開始下一張。
3. **一張 issue 一個 PR，base 一律是 `main`。** 不疊 PR：B 依賴 A，就等 A merge 再開 B。途中發現的修正（CI 權限、
   錯字）併進手上的 PR，不另開 PR。
4. **大小。** 目標是扣除 test 與 zh-TW 翻譯後少於約 400 行。明顯會更大的工作，寫 code 之前先用
   `agentintern task pull` + `dispatch` 拆成子任務。
5. **Branch 命名：** `agent/<issue>-<slug>`，例如 `agent/12-audit-evidence`；slug 取 issue 標題的 2–5 個小寫英文字。
   `agentintern task pull` 會建立它，若該 issue 已有 branch 則沿用。
6. **決策。** 設計決策寫在 PR 的 `## Decision` 段落；只有符合 [docs/adr/README.md](../adr/README.md) 的門檻才寫 ADR。
7. **紅燈不是常態。** `main` 上失敗的 workflow 一天內修好或停用，不放著繼續跑。
8. **發版。** 該版本的發版條件（[ROADMAP.md](ROADMAP.md)）全部關閉時：改 `src/agentintern/__init__.py` 的 `__version__`（版本號
   只放這裡），在 `main` 的 merge commit 打 `vX.Y.0` tag，發佈 GitHub Release（notes 列出 milestone 已關閉的
   issue），再關閉 milestone。不開 release branch：舊版需要修正時，才從 tag 切出 `release/X.Y`。

## 下一步：從 S3 到 S4

模型 token（`CLAUDE_CODE_OAUTH_TOKEN` secret，由 `claude setup-token` 產生）、狀態 label、`v0.2` milestone、agent 身分
（`alm.agent_login = "claude[bot]"`）都已設定。
剩下的缺口：

| 缺口 | 行動 | 完成定義 |
|---|---|---|
| 回饋：CI 失敗會回送 | 在真實的 CI 失敗時，由 `feedback.yml` 重新啟動 agent | `agentintern audit --evidence` 的 feedback.ci ✅：有 `ci-retry`，之後有驗證報告 |
| 回饋：卡住任務偵測 | `ops` 設定每 2 小時執行，但 GitHub 排程常延遲（2026-12-13 到 12-16 間隔 8–21 小時）；要讓它穩定執行 | `agentintern audit --evidence` 的 feedback.stuck 全天維持 ✅：最近一次成功的排程在 `[stuck] evidence_max_hours` 內 |

## 要觀察的訊號

- **阻塞率依分類**：哪個前提最常擋住 agent？那就是下一個要補的基建。
- **一次通過率**：spec 與 skill 的品質。
- **本地接手比例**：多少任務最後要人 pull？拆解後子任務的例行比例是多少？
- **agent 改到「不要碰」清單的次數**：應該是 0；不是 0 代表 policy 或 CLAUDE.md 有洞。

<!-- translated-from: DOGFOODING.md sha256:ff66c5e722df4753 -->
