# agentintern

[English](../../README.md) | **繁體中文**

[![ci](https://github.com/LIAO-JIAN-PENG/agentintern/actions/workflows/ci.yml/badge.svg)](https://github.com/LIAO-JIAN-PENG/agentintern/actions/workflows/ci.yml)
[![release](https://img.shields.io/github/v/release/LIAO-JIAN-PENG/agentintern)](https://github.com/LIAO-JIAN-PENG/agentintern/releases)
[![license](https://img.shields.io/github/license/LIAO-JIAN-PENG/agentintern)](../../LICENSE)
![python](https://img.shields.io/badge/python-3.11%2B-blue)
![zero dependencies](https://img.shields.io/badge/runtime%20dependencies-0-brightgreen)
![self-audit](https://img.shields.io/badge/self--audit-S3-blue)

**像帶實習生一樣導入 coding agent：可預期的任務、經過審查的成果、靠表現贏得的自主權。**

agentintern 不是另一個 agent，而是包在你現有 agent 周圍的環境層：決定哪些任務可以安心交出去、
要求 agent 用固定格式回報，並量測成果是不是真的被驗收。

![從 issue 到週報：分類、agent、報告、關卡、審查，以及 rework 與阻塞分支](../assets/task-flow.zh-tw.png)

> 「這一切都關乎信任。不是盲目的信任，而是投資在 agent 的環境上，讓你有理由相信它會做對的事。」
> —— Lauren Tan（@poteto），演講《All Code Is Slop (Except Mine)》大意

## 為什麼

導入 agent 平台後，團隊遇到的多半不是工具問題，而是 agent 需要的條件還沒準備好：

| 常見症狀 | 根因 | agentintern 怎麼處理 |
|---|---|---|
| agent 回「做不到」，不知道卡在哪 | 沒有結構化的失敗出口 | **阻塞報告**：Stop hook 強制，六類分類 → 基建 backlog |
| 開發反而多花 2–5 倍時間 | 派出超過 repo 能力的任務 | **盤點 + 分類檢查**：只派符合階段的「例行」任務 |
| 驗證還是人工 | 對錯靠人判斷 | **驗證報告**：每條驗收附證據，CI gate 檢查 |
| KPI 量使用率 | 投入被當成產出 | **指標**：接受數、一次通過率、阻塞率（依分類）、介入時間 |
| 複雜任務遠端做不動 | 沒有本地接手路徑 | **task pull / dispatch / done**：同一條 branch 人 ⇄ agent 交接 |

## 實習生模型

你是 senior，agent 是你帶的實習生。agentintern 把好團隊帶實習生的方式做成工具：

| 好的實習制度 | agentintern |
|---|---|
| 只派有範圍、可預期的任務 | `classify`：只派符合 repo 階段的「例行」任務 |
| 卡住要照格式來問，不能悶著 | **阻塞報告**，由 Stop hook 強制 |
| 交作業要附測試結果 | **驗證報告**，由 CI gate 檢查 |
| 上線前一定經過 senior 審查 | `review accept / rework`；高風險路徑一律需要人工 code review |
| senior 隨時可以接手 | `task pull / dispatch / done`，同一條 branch 交接 |
| 每週交週報 | `weekly`：接受數、一次通過率、阻塞分類、介入時間 |
| 表現好就給更多責任 | S0–S5 階段；自主度依數據調升或調降 |
| 安全的座位：碰不到正式環境 | hooks：稽核紀錄 + deny policy；收斂工具權限 |

CLI 指令是 `agentintern`，另有短別名 `intern`（`intern audit`、`intern task pull 12`）。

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
scripts/kind-up.sh             # 選用：本機 kind cluster，context agentintern-dev（可寫）/ agentintern-prod（唯讀）
agentintern init                 # 在你的 repo 建 config、CLAUDE.md、issue 範本、.worktreeinclude
agentintern audit                # 盤點：目前階段、最弱前提、缺口清單
agentintern labels sync          # 在 GitHub 建好 agent-ready / agent:blocked / blocked:<分類> 等 label
agentintern classify 12          # 派工前分類（exit 0 = 例行，可標 agent-ready）
agentintern auto-dispatch --dry-run  # 列出 [dispatch] auto_risk 會自動派給 agent 的例行 issue，以及其他 issue 還在等的原因
```

## 裝到別的 repo

在這份 clone 裡 `pip install` 是用來開發 agentintern 本身。要用在你的專案上：

1. 從固定的某個 commit 安裝 CLI，在你的 repo 執行 `agentintern init`，填好它寫出來的檔案。
2. 讓 repo 有一個指令就能準備好的環境、測試和 CI：S2 以上才會派工。
3. 加上 Claude GitHub App、模型 token、permissions、hooks 與 labels。
4. 從 [`templates/workflows/`](../../templates/workflows/) 複製三份 workflow（agent、獨立驗證員、report gate），
   填好要填的值，並告訴驗證員怎麼跑你的測試。
5. 把 `report-gate` 設成必過檢查；沒設之前它只是提示。

[逐步指南](MAINTAINER.md#把-agentintern-裝到別的-repo)寫明每一步做完要看到什麼。沒有測試的 repo
[走另一條路](MAINTAINER.md#沒有測試的-repo-怎麼開始)開始。GitHub 上的部分和三份範本都還沒在別的 repo 跑過。

## Claude Code plugin

`plugin/` 提供流程中 agent 那一端的能力。先安裝 CLI，裝在 `PATH` 或專案的 `.venv` 都可以，
再從本 repo 的 clone 載入 plugin：

```bash
claude --plugin-dir /path/to/agentintern/plugin
```

| 組成 | 作用 |
|---|---|
| Skills `readiness-audit`、`task-classify` | 判斷靜態規則判不了的事：repo 就緒程度、任務是否例行 |
| Skills `verify-report`、`blocked-report` | 產出 agent 結束前必須交的報告 |
| Agents `verifier`、`reviewer` | 逐條以證據驗證驗收條件；在人之前先 review 變更 |
| Hooks | 每次 tool call 前做稽核紀錄與 deny policy；停止時檢查報告 |

hooks 會執行 `PATH` 上的 `agentintern`。`PATH` 上沒有時，依下列順序找第一個有 `.venv/bin/agentintern` 的位置：
session 啟動時的目錄、repo（或 worktree）根目錄、git worktree 的主 checkout。都沒有時，每個 hook 顯示一行提示，
讓工作繼續進行，不做紀錄也不做檢查。本 repo 的 `.claude/settings.json` 用同一行指令。

## 指令一覽

| 指令 | 對應做法 |
|---|---|
| `agentintern audit [--json] [--strict] [--evidence] [--min-stage S2]` | 六前提盤點、CI gate |
| `agentintern classify <issue> [--comment --label]` | 派工前分類檢查 |
| `agentintern report validate\|render\|post\|extract\|example` | 驗證報告／阻塞報告 |
| `agentintern report draft --task <n> [--base origin/main] [--junit <file>]` | 依 issue、`git diff --numstat` 與 JUnit XML 預填驗證報告（略過、失敗、錯誤的測試都不算通過） |
| `agentintern report opinion <pr> --from <檔案> --head <sha>` | 在 agent PR 留下獨立驗證員的意見（只供參考，不改 label），附 opinion marker |
| `agentintern report usage <issue> --from <agent JSON 輸出檔>` | 在 issue 留言記錄 agent 這次執行的 model、tokens、成本與耗時，附 usage marker |
| `agentintern review accept <issue>` / `review rework <issue> --reason` | 人的決定（寫入 marker 供指標計算） |
| `agentintern task list [--remote\|--local] [--state open\|closed\|all] [--label <name>] [--json]` | ALM 上和本機拉下來的任務，依流程狀態分組，並顯示 worktree、branch 和未 commit 的改動 |
| `agentintern task show <issue>` | 單一任務：流程狀態、labels、負責人、留言數、本機資料夾、spec |
| `agentintern task pull\|dispatch\|done <issue>` | 人 ⇄ agent 交接 |
| `agentintern task clean [<issue> ...] [--dry-run]` | 刪除已 closed 任務的本機資料夾（含 worktree；可指定任務編號，不指定則全部）；open、ALM 上找不到、有未 commit 改動的會略過 |
| `agentintern claim pr\|issue <n> --session <id> [--purpose] [--ttl]` / `release [<kind> <n>]` / `claims` | 讓一個本機 session 鎖住某個 PR 或 issue，同時開的其他 session 會跳過它；30 分鐘沒續約就過期；存在 git common dir，所有 worktree 共用 |
| `agentintern metrics` / `weekly` | 指標與週報 |
| `agentintern stuck [--comment]` | 卡住偵測 |
| `agentintern hook pre-tool-use\|stop` | Claude Code hooks（稽核、policy、必交報告） |
| `agentintern log verify` | 驗證 hash-chain 稽核紀錄 |
| `agentintern language` | 印出目前生效的輸出語言 |

## 輸出語言

報告、盤點、分類結果、週報，以及自動留在 ALM 上的留言，可以是英文（`en`）或繁體中文（`zh-TW`）。
agent 也會被要求用同一種語言撰寫 PR 描述、issue 留言和報告內容。

```bash
agentintern --language zh-TW report render .agentintern/out/verify.json   # 單一指令
AGENTINTERN_LANGUAGE=zh-TW agentintern weekly                              # 整個 shell 或 CI job
```

```toml
[project]
language = "zh-TW"   # 整個 repo，本機與遠端 agent 都適用
```

優先順序：`--language` > `AGENTINTERN_LANGUAGE` > `[project] language` > `en`。不論選哪種語言，機器契約都維持英文
（marker、JSON key、列舉值、label），所以 metrics 和 CI report gate 不受影響。驗收條件一律照原文引用，不翻譯。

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

| 角色 | 企業常見選擇 | agentintern MVP |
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

這個 repo 用 agentintern 管理自己：`agentintern audit --evidence` 目前判定 **S3**，最弱前提是「回饋」
（還沒有 CI 失敗後重新啟動 agent 的紀錄）。CI 會擋下任何讓階段掉到 S2 以下的 PR。詳見 [DOGFOODING.md](DOGFOODING.md)。

## 文件

- [架構](ARCHITECTURE.md)
- [Roadmap](ROADMAP.md)
- [詞彙表](GLOSSARY.md)
- [維護者指南](MAINTAINER.md)
- [ADR](../adr/)（僅英文）

每份文件都有英文版（主版本）與繁體中文版（放在 `docs/zh-tw/`），ADR 例外，只有英文版。翻譯落後於英文版時 CI 會失敗。

License：[Apache-2.0](../../LICENSE)。

<!-- translated-from: README.md sha256:c3a1c1498f843154 -->
