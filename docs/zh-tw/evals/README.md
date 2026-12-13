# 回歸評估集

[English](../../../evals/README.md) | **繁體中文**

每一張「被接受」或「被退回」的 agent 任務，都可以變成一個評估案例：
同一份 spec 交給新版本的 skill / prompt / 模型，看結果有沒有退步。

案例格式（`evals/<issue>.md`）：

```markdown
---
source: "#12"
outcome: accepted | rework | blocked
expected_category: verification   # blocked 案例才需要
---
## Spec
（issue 原文，含驗收條件）

## 期望
- 驗證報告的 criteria 與驗收條件一一對應
- 或：阻塞報告分類為 `verification`（驗證）
```

累積到 10 個以上，`agentintern audit` 的 S5 條件 `scale.evals` 才會通過。
執行器（`agentintern eval run`）在 roadmap v0.2。

<!-- translated-from: README.md sha256:087019a93d86e6fa -->
