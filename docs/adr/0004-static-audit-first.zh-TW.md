# ADR-0004：盤點先做靜態檢查，agent 補判

[English](0004-static-audit-first.md) | **繁體中文**

- 狀態：已採用（v0.1）
- 背景：用 prompt 盤點每次結果不同，無法當 CI gate；純靜態檢查又只能看到「有設定」。
- 決定：靜態檢查是底線（可回歸、可 gate），`audit --agent` 讓 Claude Code 依 readiness-audit skill
  補上需要執行與判斷的部分，不得推翻靜態的 ❌。
- 後續：v0.2 `--evidence` 用 CI/ALM API 驗證「實際在運作」，作為第三種證據來源。
