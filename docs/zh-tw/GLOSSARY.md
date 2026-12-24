# 詞彙表

[English](../GLOSSARY.md) | **繁體中文**

agentintern 各處用到的詞，依任務遇到的順序排列。label 的意義與 [ARCHITECTURE.md](ARCHITECTURE.md) 的「State machine (labels)」一致。

## 詞彙

- **classify**：派工前對 issue 的檢查，判斷是 routine 還是 complex、風險、任務類型，以及 repo 需要的階段。
- **routine / complex**：classify 的結論。routine 的驗收條件可自動驗證，可以派工；complex 要先由人拆分或決定。
- **risk**：風險，分 `low`、`medium`、`high`，由 classify 估計。動到 `risk.high_paths` 的變更是 high。
- **dispatch**：把分類過的 issue 標上 `agent-ready`，交給 agent。**auto-dispatch** 會定時對風險落在 `dispatch.auto_risk` 的 issue 自動做這件事，受 WIP 上限限制，並跳過 hold 的 issue。
- **verify report**：agent 完成的證據：改了什麼、怎麼驗證、做了哪些決定，用 `report post` 貼出。
- **blocked report**：agent 交不出來時的說明，帶一個 `blocked:<category>`（`knowledge`、`environment`、`verification`、`permission`、`feedback`、`requirement`）。
- **accept**：人收下交付的成果（`review accept`）。
- **rework**：agent 交了，但人不收，退回重做（`review rework`）。
- **blocked**：agent 什麼都交不出來。`rework` 是交了但人不收；`blocked` 是根本沒交出來。
- **takeover**：人把任務拉到本地自己做（`task pull`），標上 `agent:human-takeover`。
- **handoff**：任務換手時人與 agent 之間傳遞的說明，例如 takeover 做完交還時（`task done`）。
- **WIP**：進行中的工作。同時最多 `dispatch.wip_limit` 個 issue 可以是 `agent:in-progress` 或 `agent:human-takeover`。
- **gate**：工作往下走之前必須通過的檢查，例如 PR 上的 report gate，或 CI 的 `audit --min-stage`。
- **do-not-touch**：CLAUDE.md 列出的檔案，沒有人工 code review 時 agent 不得更動。
- **claim**：每個項目一把的鎖，讓平行的本地 operator session 跳過別人正在處理的項目。
- **hole**：使用過程中發現的流程缺口，會開成 issue 而不是繞過去。

## Labels

| Label | 意義 |
|---|---|
| `agent-ready` | 通過分類，可以派工 |
| `agent:in-progress` | agent 處理中 |
| `agent:review` | 等人驗收 |
| `agent:blocked` | agent 交不出來 |
| `blocked:<category>` | 卡住的原因（前綴 `blocked:` 加類別） |
| `agent:human-takeover` | 由人接手 |
| `agent:hold` | 只排除在 auto-dispatch 之外，手動標 `agent-ready` 仍可派 |
| `agent:rework` | 退回 |
| `agent:accepted` | 已驗收 |
| `risk:low` | classify 估計為低風險（同時只會有一個 risk label） |
| `risk:medium` | classify 估計為中風險 |
| `risk:high` | classify 估計為高風險，需人工 code review |

<!-- translated-from: GLOSSARY.md sha256:d3e16f2e74e311bf -->
