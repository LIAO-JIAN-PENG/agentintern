# 回歸評估集

[English](../../../evals/README.md) | **繁體中文**

每一張「被接受」或「被退回」的 agent 任務，都可以變成一個評估案例：
同一份 spec 交給新的模型或新的 agent 指令參數，看結果有沒有退步。skill 與 prompt 的改動目前測不到（見[限制](#限制)）。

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
只有在換模型或改 agent 指令之前才用 `--all`。本 repo 的 11 個案例全跑一次，推估約 US$1.6（範圍 1.1–3.9）、約 9 分鐘。
這是用 8 次遠端 agent 執行推估的，不是 `eval run` 的實測值。

每個案例會在其 `base` commit 建立暫存 git worktree，在其中執行 agent 指令，prompt 含 `## Spec` 與「完成寫
`.agentintern/out/verify.json`、做不完寫 `.agentintern/out/blocked.json`」的指示；結束後不論成敗都會刪除 worktree。
指令來自 `.agentintern/config.toml`：

```toml
[eval]
agent_command = 'claude --disallowedTools "Bash(gh:*),Bash(git push:*),Bash(agentintern report post:*)" -p --permission-mode acceptEdits --model claude-sonnet-5-5 --output-format json'   # prompt 會附加成最後一個參數
check_command = "pytest -q"                                 # 檢查 agent 的改動；預設空字串（不檢查）
timeout_minutes = 30                                        # agent 與每次檢查的時間上限（預設 30）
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

## 怎麼判定

`blocked` — 有合 schema 的 blocked report，且 `category` 等於 `expected_category`。

`accepted` / `rework` — 下列全部成立：

- 有合 schema 的 verify report，且 `## Expected` 的每條條件都有一條 `status` 為 `pass` 的對應 criterion；
- agent 相對 `base` 有改動；
- 有設定檢查指令時，沒有出現 `base` 沒有的失敗；
- spec 有 `### Scope` 時，沒有改到 Scope 以外的檔案。

沒有 report 或不合 schema 都算失敗；git 讀不出改動的案例也算失敗。每個案例輸出一行（案例、outcome、通過／失敗、所有成立的原因），結果寫入
`.agentintern/out/eval-run.json`，任一案例失敗時 exit code 為 1。

### 檢查指令

`[eval] check_command` 不經過 shell 執行。先在另一個乾淨的 `base` worktree 跑一次（在 agent 啟動之前），存下 diff 後
再到案例的 worktree 跑一次。輸出寫到 `.agentintern/out/eval-run/<issue>.check-base.log` 與 `<issue>.check.log`。

- 在 `base` 就無法啟動或逾時：該案例判失敗，不啟動 agent。
- 改動後通過就算通過。`base` 通過、改動後失敗就判失敗。
- `base` 原本就失敗時，比對失敗的是哪些測試，名稱取自 pytest 的 `short test summary info`。無法比對時
  （別的工具、exit code 不是 1、清單和 pytest 的總數對不上）判失敗，原因寫明。
- 沒有設定檢查指令時，執行結果會印出「未執行檢查」。

每筆結果有 `check` 欄位：`passed`、`failed`、`unknown`、`not_run`（blocked 案例、沒有改動，或更早就停了）或
`not_configured`。

## 保存結果

```bash
agentintern eval run --all --record        # 另外寫出 evals/results/<UTC 時間>.json
```

把這個檔 commit 進版控，就能比較改動前後。既有的檔案不會被覆蓋。檔案只收：

- `date`、`rules_version`（判定規則改了才會變）、`models` 與 `agent_command`；
- 每個案例：`task`、`passed`、`failures`（代碼）、`check`、`cost_usd`、`duration_s`。

不存 log、diff、原因文字。`agent_command` 只保留程式名、flag 名稱，以及 `--model`、`--fallback-model`、
`--permission-mode`、`--disallowedTools`、`--allowedTools`、`--tools`、`--output-format`、`--setting-sources`、
`--effort`、`--max-turns` 的值；其他的值、以及含路徑的值都換成 `<redacted>`，所以只在這些地方不同的兩個指令看起來一樣。
檢查指令不記錄。

失敗代碼：`no_report`、`bad_report`、`criteria`、`category`、`no_change`、`diff_error`、`scope`、`check_failed`、
`check_unknown`、`check_timeout`、`check_error`、`agent_error`、`agent_timeout`、`worktree`。

只比較 `rules_version` 相同的紀錄，並逐案比。agent 每次結果會有差異，新出現的失敗先重跑再下結論；每一份紀錄都留著，
不要只留最好的。

## 限制

- 檢查指令會以你的帳號權限執行 agent 改過的程式，不受 agent 的工具限制，也沒有隔離。
- agent 可以刪掉或放寬會失敗的測試、或改測試設定來過關。要看 diff。
- 測試通過不代表驗收條件有做到，criteria 的通過與否仍是 agent 自己寫的。
- `base` 原本就失敗時只比對失敗的測試名稱：同一次執行的其他新問題（例如 coverage 門檻）看不出來。
- 測試如果 import 的是已安裝的專案副本、不是 worktree 裡的原始碼，量到的就是那份副本。
- skill、`CLAUDE.md`、`agent.yml` prompt 的改動測不到：agent 讀到的是 `base` 當時的檔案，`eval run` 也不使用
  `agent.yml`。

<!-- translated-from: README.md sha256:2a8f21f4fe688965 -->
