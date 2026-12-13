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

執行器（`agentintern eval run`）在 roadmap v0.2。

<!-- translated-from: README.md sha256:c567f49ea08ec6d1 -->
