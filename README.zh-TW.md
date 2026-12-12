# agentflow

[English](README.md) | **繁體中文**

> 把 git-flow 升級成 **agent-flow**：不是讓 agent 寫更多 code，而是把團隊的判斷力放進環境，
> 讓你**有理由**相信 agent 會做對的事。

> 「這一切都關乎信任。不是盲目的信任，而是投資在 agent 的環境上，讓你有理由相信它會做對的事。」
> —— Lauren Tan（@poteto），演講《All Code Is Slop (Except Mine)》大意

## 為什麼

導入 agent 平台後，團隊遇到的多半不是工具問題，而是 agent 需要的條件還沒準備好：

| 常見症狀 | 根因 | agentflow 怎麼處理 |
|---|---|---|
| agent 回「做不到」，不知道卡在哪 | 沒有結構化的失敗出口 | **阻塞報告**：Stop hook 強制，六類分類 → 基建 backlog |
| 開發反而多花 2–5 倍時間 | 派出超過 repo 能力的任務 | **盤點 + 分類檢查**：只派符合階段的「例行」任務 |
| 驗證還是人工 | 對錯靠人判斷 | **驗證報告**：每條驗收附證據，CI gate 檢查 |
| KPI 量使用率 | 投入被當成產出 | **指標**：接受數、一次通過率、阻塞率（依分類）、介入時間 |
| 複雜任務遠端做不動 | 沒有本地接手路徑 | **task pull / dispatch / done**：同一條 branch 人 ⇄ agent 交接 |

## 核心模型

**Agent 能做的範圍 = 六個前提的交集**：知識（`knowledge`）、環境（`environment`）、驗證（`verification`）、
權限（`permission`）、回饋（`feedback`）、需求（`requirement`）。括號內是報告與 label 使用的識別字。
階段（S0–S5）由**最弱的前提**決定 —— 驗證還是人工，就停在 S2，不論平台多好用。

```
S0 對話 → S1 能讀 → S2 能建能測 → S3 能驗證 → S4 閉環 → S5 規模化
```

## 快速開始

```bash
pip install -e ".[dev]"        # 或 scripts/dev-up.sh
agentflow init                 # 在你的 repo 建 config、CLAUDE.md、issue 範本、.worktreeinclude
agentflow audit                # 盤點：目前階段、最弱前提、缺口清單
agentflow labels sync          # 在 GitHub 建好 agent-ready / agent:blocked / blocked:<分類> 等 label
agentflow classify 12          # 派工前分類（exit 0 = 例行，可標 agent-ready）
```

## 指令一覽

| 指令 | 對應做法 |
|---|---|
| `agentflow audit [--json] [--strict] [--min-stage S2]` | 六前提盤點、CI gate |
| `agentflow classify <issue> [--comment --label]` | 派工前分類檢查 |
| `agentflow report validate\|render\|post\|extract\|example` | 驗證報告／阻塞報告 |
| `agentflow review accept\|rework <issue> --reason` | 人的決定（寫入 marker 供指標計算） |
| `agentflow task pull\|dispatch\|done <issue>` | 人 ⇄ agent 交接 |
| `agentflow metrics` / `weekly` | 指標與週報 |
| `agentflow stuck [--comment]` | 卡住偵測 |
| `agentflow hook pre-tool-use\|stop` | Claude Code hooks（稽核、policy、必交報告） |
| `agentflow log verify` | 驗證 hash-chain 稽核紀錄 |

## 一張 issue 的生命週期

```
人：寫 spec（issue 範本強制驗收條件）
 └─ 標 agent-ready ─▶ agent.yml：classify ─┬─ 複雜 → 理由貼回 issue，移除 label
                                          └─ 例行 → Claude Code 實作
                                                    ├─ 做完 → 驗證報告 + PR → CI + report gate
                                                    │          └─ CI fail → feedback.yml 回送 → agent 修
                                                    └─ 做不到 → 阻塞報告（六類之一）+ 已完成部分照樣 push
人：review accept / rework，或 task pull 到本地接手 → 拆子任務 → task dispatch 派回
```

## 全部採用開源／免費元件

| 角色 | 企業常見選擇 | agentflow MVP |
|---|---|---|
| ALM | Azure DevOps、Jira、GitLab | GitHub Issues/PR（adapter 介面已預留 ADO、GitLab） |
| CI/CD | Azure Pipelines、Jenkins、GitLab CI | GitHub Actions |
| 遠端 agent runtime | 託管式 agent 平台 | [claude-code-action](https://github.com/anthropics/claude-code-action)（之後：Agent SDK 自架 runner） |
| 測試環境 | 自建 Kubernetes | GitHub Pages 狀態頁（之後：kind/k3d + Helm review app） |
| 儀表板 | agent 平台內建儀表板 | 週報 + 靜態狀態頁 |
| 稽核紀錄 | SIEM | hash-chain JSONL + Actions artifact（之後：MinIO Object Lock / Loki） |
| 密鑰 | 雲端 key vault | GitHub Secrets（之後：SOPS + age） |

唯一的付費項目是模型 API。

## Dogfooding

這個 repo 用 agentflow 管理自己：`agentflow audit` 目前判定 **S3**，最弱前提是「權限」
（還沒有 agent 專用身分）。CI 會擋下任何讓階段掉到 S2 以下的 PR。詳見 [docs/DOGFOODING.zh-TW.md](docs/DOGFOODING.zh-TW.md)。

## 文件

- [架構](docs/ARCHITECTURE.zh-TW.md)
- [Roadmap](docs/ROADMAP.zh-TW.md)
- [ADR](docs/adr/)

每份文件都有英文版（主版本）與繁體中文版（`*.zh-TW.md`）。

License：Apache-2.0（建立 GitHub repo 時用 license picker 加入 LICENSE 檔）。
