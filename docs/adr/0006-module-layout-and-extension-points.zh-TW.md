# ADR-0006：模組配置與擴充點

[English](0006-module-layout-and-extension-points.md) | **繁體中文**

- 狀態：已採用（v0.1）
- 背景：MVP 的 `cli.py` 含有業務邏輯（`report post` / `review` / `stuck` 的 label 轉移、label 顏色表、從 PR 擷取報告、
  `audit --agent` 呼叫）；marker 字串散落在五個模組；label 轉移同時出現在 `cli.py` 與 `task.py`；`get_alm` 寫死
  provider。路線圖要加的 `audit --evidence`、`eval`、ADO / GitLab adapter 都得改這些分散的地方。
- 決定：
  - `markers.py` 是唯一寫入或解析 `<!-- agentintern:... -->` marker 的地方（指標的契約）。
  - `workflow.py` 擁有 label 狀態機；`cli/` 與 `task.py` 呼叫它，不再自己設 label。
  - `audit/` 改為 package：`model`（結果型別）、`checks`（靜態 `CHECKS` registry）、`engine`（stage 計算）、
    `agent`（`--agent`）。證據來源之後以新模組放在 `checks` 旁邊。
  - `alm.PROVIDERS` 是 registry；新增 ALM = 一個模組 + 一筆登記。
  - `cli/` 改為 package，每組指令一個模組並提供 `register(sub)`；`agentintern.cli:main` 不變。
  - `hooks.py`、`audit_log.py`、`pyproject.toml` 不搬動（禁止觸碰清單）。
  - `tests/test_layering.py` 強制依賴規則，避免日後腐化。
- 影響：公開 import 路徑（`agentintern.audit.run`、`agentintern.alm.get_alm`、`agentintern.cli.main`、`agentintern.reports`）
  維持可用；路線圖每一項都只有一個明確的落點。
