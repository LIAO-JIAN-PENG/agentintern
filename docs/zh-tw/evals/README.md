# 回歸評估集

[English](../../../evals/README.md) | **繁體中文**

每一張「被接受」或「被退回」的 agent 任務，都可以變成一個評估案例：
同一份 spec 交給新版本的 skill / prompt / 模型，看結果有沒有退步。

案例格式（`evals/<issue>.md`）：

```markdown
---
source: "#12"
outcome: accepted | rework | blocked
base: 3f2a9c1   # 任務第一次派工之前 origin/main 的最後一個 commit
expected_category: verification   # blocked 案例才需要
---
## Spec
（issue 原文，含驗收條件）

## 期望
- 驗證報告的 criteria 與驗收條件一一對應
- 或：阻塞報告分類為 `verification`（驗證）
```

累積到 10 個以上，`agentintern audit` 的 S5 條件 `scale.evals` 才會通過。

把已結束的任務收錄成案例：

```bash
agentintern eval capture 12          # 寫出 evals/12.md
agentintern eval capture 12 --force  # 覆寫既有案例
```

`outcome` 為 `accepted`（有 accept marker、沒有 rework）、`rework`（同時有 accept 與 rework marker）或
`blocked`（最後一個報告是阻塞報告，並寫入 `expected_category`）。`base` 是第一個派工訊號（routine 分類或 `pull`）
之前 `origin/main` 的最後一個 commit。沒有 accept marker 也沒有阻塞報告的任務無法收錄。

用 agent 重跑案例並比對結果：

```bash
agentintern eval run --case 12 --case 13   # 指定案例（可重複）
agentintern eval run --limit 3             # 前 3 個案例
agentintern eval run --all                 # 全部案例
```

三種選法必須擇一；都沒給時指令失敗，且不會啟動 agent。每次執行都會消耗 agent 額度，先用 `--case` 或 `--limit`，
只有在 skill / prompt / model 要上線前才用 `--all`。

每個案例會在其 `base` commit 建立暫存 git worktree，在其中執行 agent 指令，prompt 含 `## Spec` 與「完成寫
`.agentintern/out/verify.json`、做不完寫 `.agentintern/out/blocked.json`」的指示；結束後不論成敗都會刪除 worktree。
指令來自 `.agentintern/config.toml`：

```toml
[eval]
agent_command = 'claude --disallowedTools "Bash(gh:*),Bash(git push:*),Bash(agentintern report post:*)" -p --permission-mode acceptEdits --model claude-sonnet-5-5 --output-format json'   # prompt 會附加成最後一個參數
timeout_minutes = 30                                        # agent 執行超過此分鐘數會被終止（預設 30）
```

agent 超過 `timeout_minutes` 會被終止，該案例判為失敗，原因寫明超時。agent 的 stdout 與 stderr 寫入
`.agentintern/out/eval-run/<issue>.log`，`eval-run.json` 每筆結果的 `log` 欄位指向該檔。
`.agentintern/out/eval-run/` 底下的檔案不會被當成 report。

預設指令把 model 固定為 `claude-sonnet-5-5`（與 `.github/workflows/agent.yml` 相同）、使用 `--output-format json`，並禁止
`gh`、`git push` 與 `agentintern report post` 這三類 Bash 指令。prompt 也會告訴 agent 這是 eval 重跑：只寫 report 檔，
不要 commit、push、開 PR 或 post report。

log 是 JSON 時，`eval-run.json` 每筆結果多 `duration_s`、`turns`、`cost_usd` 三個欄位；不是 JSON 時三者為 `null`，案例照常判定。
每個案例的輸出行會附上耗時與花費（未知時顯示 `-`）。

刪除 worktree 前，agent 相對 `base` 的改動（含未 commit 的修改與新檔案，不含 `.agentintern/out/` 底下的 report 檔）
會存成 `.agentintern/out/eval-run/<issue>.diff`，`eval-run.json` 每筆結果的 `diff` 欄位指向該檔。

案例的 `## Spec` 若有 `### Scope` 段落（檔案、目錄或 glob 的條列），改動的檔案超出 Scope 就判為失敗，原因會列出超出的檔案；
沒有 `### Scope` 段落則不做這項檢查。

通過條件：`accepted` / `rework` — 有合 schema 的 verify report，且 `## Expected` 的每條條件都有一條 `status` 為
`pass` 的對應 criterion；`blocked` — 有合 schema 的 blocked report，且 `category` 等於 `expected_category`。
沒有 report 或不合 schema 都算失敗。每個案例輸出一行（案例、outcome、通過／失敗、原因），結果寫入
`.agentintern/out/eval-run.json`，任一案例失敗時 exit code 為 1。

<!-- translated-from: README.md sha256:98fafc27e95c0e76 -->
