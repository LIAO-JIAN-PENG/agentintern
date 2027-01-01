# 外部試用

[English](../PILOT.md) | **繁體中文**

#154 第一階段（#192）：對三個不是 agentintern 的公開 repository 做只讀盤點，看 `agentintern init` 要改多少東西、
文件漏了哪些步驟，以及 `agentintern audit` 對別人的專案準不準。本文不評論這些專案的好壞。

2026-12-24 執行，agentintern 0.2.0（`54dd34f`）。

## 摘要

- 階段：**三個 repo 都是 `init` 之前 S0、之後 S1**。升上去完全來自 `init` 寫入、還沒填的 `CLAUDE.md`。
- `init` 之後的 45 項結果（15 項檢查 × 3 個 repo）：**32 項對、10 項誤判、3 項無法判斷**。
- 三個 repo 目前都裝不上遠端 agent 與驗證員。

## Repository

| 類型 | Repository | Commit | Commit 日期 |
|---|---|---|---|
| 穩定系統 | [ueberdosis/hocuspocus](https://github.com/ueberdosis/hocuspocus) | `2fc7c98b26dc24174eee77229e50985a368e7d27` | 2026-12-17 |
| 舊系統 | [OpenUserJS/OpenUserJS.org](https://github.com/OpenUserJS/OpenUserJS.org) | `bf6aeb85192c0789a3453ad795284c6e4616428d` | 2026-12-19 |
| 剛起步 | [replynodes/jev-web-analyzer](https://github.com/replynodes/jev-web-analyzer) | `379342c44359bb3c177a807a1311bbfd293ceaa2` | 2026-11-20 |

## 做法

每個 repository 做 shallow clone，之後只讀檔案。沒有執行它們的程式、測試、安裝腳本、hooks 或 submodule，也沒有在
GitHub 上對它們做任何寫入（不 fork、不開 issue、不送 PR）。issue 數量與 check run 是同一天用唯讀的 `gh` 查詢取得。
操作步驟出自 `README.md` 與 `docs/MAINTAINER.md`；文件沒寫到的部分見下一節。

```bash
scripts/dev-up.sh                        # 在 agentintern 的 clone 裡（README 的 Quick start）
.venv/bin/agentintern -C <副本> audit    # init 之前，當基準
.venv/bin/agentintern -C <副本> init
.venv/bin/agentintern -C <副本> audit    # 再加 --json 跑一次
```

沒跑的：`kind-up.sh`（選用）、`labels sync`（會寫 GitHub）、`classify`、`auto-dispatch`、Claude Code plugin、
`audit --evidence` 與 `audit --agent`。

判定標準：結果和該 commit 的檔案一致是**對**，檔案顯示相反是**誤判**，答案取決於 repository 外面的東西是**無法判斷**。

## 文件沒寫到的步驟

以下每一步都要自己猜。

1. **在別的 repository 裡呼叫 CLI。** Quick start 把 agentintern 裝在它自己的 clone 裡，接著就說在「your repo」跑
   `init`。兩份文件都沒說要先啟用那個環境，或用路徑呼叫 `.venv/bin/agentintern`。
2. **指定目標。** `-C <path>` 只出現在 `agentintern --help`，兩份文件都沒有。
3. **`init` 改了什麼。** README 列出它建立的檔案，沒說它還會在 `.gitignore` 後面加內容。
4. **`init` 和 `audit` 之間要做什麼。** 只有 `init` 印出的 `Next:` 那行說要填 `CLAUDE.md`。
5. **要 commit 什麼、設定什麼。** 兩份文件都沒說新檔要不要 commit，也沒說 `[alm] repo`、`agent_login`、
   `[risk] high_paths` 怎麼填。
6. **`.claude/settings.json`。** S2 要求要有，`init` 不建立，文件也沒說怎麼寫。
7. **遠端 agent、驗證員、ops。** README 描述了 issue 的生命週期，但兩份文件都沒說怎麼把 workflow 裝到別的
   repository。

## `init` 改了哪些東西

三個 repo 相同：新增四個檔案，`.gitignore` 後面加 5 行，沒有改到任何既有的行。

| 檔案 | 變更 |
|---|---|
| `.agentintern/config.toml` | 新增，14 行 |
| `CLAUDE.md` | 新增，34 行 |
| `.worktreeinclude` | 新增，3 行 |
| `.github/ISSUE_TEMPLATE/agent-task.yml` | 新增，38 行 |
| `.gitignore` | 尾端加 5 行 |

## Audit 結果

### init 之後

每格是 `audit` 報的狀態，加上人工核對的判定。

| 檢查 | 階段 | hocuspocus | OpenUserJS.org | jev-web-analyzer |
|---|---|---|---|---|
| `knowledge.doc` | S1 | ✅ 誤判 | ✅ 誤判 | ✅ 誤判 |
| `knowledge.commands` | S2 | ✅ 誤判 | ✅ 誤判 | ✅ 誤判 |
| `env.devup` | S2 | ✅ 誤判 | ❌ 對 | ❌ 對 |
| `env.worktree` | S2 | ✅ 對 | ✅ 無法判斷 | ✅ 對 |
| `verify.tests` | S2 | ✅ 對 | ❌ 對 | ❌ 誤判 |
| `perm.settings` | S2 | ❌ 對 | ❌ 對 | ❌ 對 |
| `verify.ci` | S3 | ⚠️ 誤判 | ⚠️ 誤判 | ❌ 對 |
| `verify.deploy` | S3 | ❌ 對 | ❌ 無法判斷 | ❌ 無法判斷 |
| `verify.report` | S3 | ❌ 對 | ❌ 對 | ❌ 對 |
| `req.template` | S3 | ✅ 對 | ✅ 對 | ✅ 對 |
| `perm.identity` | S4 | ❌ 對 | ❌ 對 | ❌ 對 |
| `feedback.ci` | S4 | ❌ 對 | ❌ 對 | ❌ 對 |
| `feedback.stuck` | S4 | ❌ 對 | ❌ 對 | ❌ 對 |
| `scale.metrics` | S5 | ❌ 對 | ❌ 對 | ❌ 對 |
| `scale.evals` | S5 | ❌ 對 | ❌ 對 | ❌ 對 |
| **階段** | | S1 | S1 | S1 |

有七項檢查在三個 repo 的依據相同，占 32 項「對」裡的 21 項：

| 檢查 | 依據 |
|---|---|
| `perm.settings` | 沒有 `.claude/` 目錄 |
| `verify.report` | 沒有任何 workflow 或 skill 產生或檢查 verify report |
| `perm.identity` | 新的 `.agentintern/config.toml` 裡 `agent_login` 是空的 |
| `feedback.ci` | 沒有 `workflow_run` 的 workflow |
| `feedback.stuck` | 沒有定期偵測卡住的任務（OpenUserJS.org 的 `lock-threads.yml` 有排程，但做的是鎖住已關閉的 issue） |
| `scale.metrics` | 沒有 workflow 跑 `agentintern metrics` 或 `weekly` |
| `scale.evals` | 沒有 `evals/` 目錄 |

### init 之前

三個 repo 都是 S0。和上表不同的有四項：

| 檢查 | 結果與判定 |
|---|---|
| `knowledge.doc` | 三個都是 ❌ 對：沒有 `CLAUDE.md` 或 `AGENTS.md`。知識寫在別處（`CONTRIBUTING.md`、`README.md`、`.github/CONTRIBUTING.md`），`audit` 不讀 |
| `knowledge.commands` | 三個都是 ❌ 對，原因同上 |
| `env.worktree` | 三個都是 ⚠️：jev-web-analyzer 是對的（它需要 `.env.local`），hocuspocus 是對的（檔案確實沒有，但也找不到需要複製的檔），OpenUserJS.org 無法判斷 |
| `req.template` | 三個都是 ❌ 對：既有範本都沒有驗收條件欄位 |

### hocuspocus

| 檢查 | 依據 |
|---|---|
| `knowledge.doc` | `CLAUDE.md` 是範本：`Architecture` 標題下面只有註解。`README.md` 與 `CONTRIBUTING.md` 裡沒找到架構說明 |
| `knowledge.commands` | 範本只有註解掉的 Maven 範例；真正的指令在 `CONTRIBUTING.md:18-27` |
| `env.devup` | `docker-compose.yml:3-7` 只啟動 Redis；`pnpm install` 仍是另一步（`CONTRIBUTING.md:18`） |
| `env.worktree` | 沒有程式載入本機 env 檔（沒有 `dotenv` 或 `--env-file`）；CI 用環境變數傳 Redis 設定（`.github/workflows/build.yml:75-76`） |
| `verify.tests` | `tests/` 下有 107 個 TypeScript 檔；`package.json:44` 是 `"test": "ava"` |
| `verify.ci` | `.github/workflows/build.yml:10` 在 `pull_request` 觸發，`:73` 跑 `pnpm test`；應該是 ✅ |
| `verify.deploy` | 是函式庫：`.github/workflows/publish.yml` 發佈 npm 套件，沒有設定任何測試環境 |
| `req.template` | `init` 帶來的 `agent-task.yml` 要求必填；既有三個 Markdown 範本沒有這個欄位 |

### OpenUserJS.org

| 檢查 | 依據 |
|---|---|
| `knowledge.doc` | `CLAUDE.md` 是沒填的範本 |
| `knowledge.commands` | 範本沒有任何真實指令；`.github/CONTRIBUTING.md:53` 有 `npm start`，測試指令不存在 |
| `env.devup` | MongoDB、OAuth application、修改 `models/settings.json` 都要手動（`.github/CONTRIBUTING.md:27-53`） |
| `env.worktree` | 設定來自環境變數和一個有追蹤的檔案，不是 env 檔；看不出通用清單夠不夠 |
| `verify.tests` | 沒有測試檔，`package.json` 沒有 `test` script |
| `verify.ci` | 只有 `lock-threads.yml` 與 `manage-unlabeled-issues.yml` 兩個 workflow，都不 build 也不測試，應該是 ❌ |
| `verify.deploy` | 沒有部署 workflow；網站怎麼部署不在 repository 裡 |
| `req.template` | `init` 帶來的 `agent-task.yml` 要求必填；既有三個 form 沒有這個欄位 |

### jev-web-analyzer

| 檢查 | 依據 |
|---|---|
| `knowledge.doc` | `CLAUDE.md` 是沒填的範本；`README.md:263` 有 `Architecture` 章節，`audit` 沒讀 |
| `knowledge.commands` | 範本沒有任何真實指令；真正的指令在「Run the checks」（`README.md:203`） |
| `env.devup` | 要 `pnpm install`、手動建立 `.env.local`，再 `pnpm dev` |
| `env.worktree` | 應用程式需要 `.env.local`（`README.md:180`），產生的清單有包含 |
| `verify.tests` | 28 個 `*.test.ts` 和原始碼放在一起（`app/`、`components/`、`lib/`、`scripts/`）；`package.json:12` 是 `"test": "vitest run"` |
| `verify.ci` | 沒有 `.github/` 目錄，固定的那個 commit 也沒有任何 check run |
| `verify.deploy` | 沒有部署設定，但 README 連到線上 demo，代表是從別處部署 |
| `req.template` | `init` 帶來的 `agent-task.yml` 要求必填；原本沒有任何範本 |

## 發現的問題

只列在這裡；沒有開 issue，也沒有改程式。路徑指 agentintern 的 `54dd34f`。

1. **沒填的 `CLAUDE.md` 會通過。** `knowledge.doc` 與 `knowledge.commands` 比對到範本的標題，所以光是 `init` 就讓
   repository 從 S0 升到 S1（3 個中 3 個）。
2. **範本寫了不成立的事。** 它叫 agent 跑 `scripts/dev-up.sh`（三個 repo 都沒有），並從 `main` 開分支，而
   OpenUserJS.org 的 default branch 是 `master`（`src/agentintern/scaffold.py:46`、`:51`）。
3. **CI 裡的 `pnpm test` 不被當成測試指令**（`src/agentintern/audit/checks.py:47-49`）。
4. **和原始碼放在一起的測試找不到**：只認從根目錄算起的五個固定路徑（`checks.py:100`）。
5. **任何 workflow 都會讓 `verify.ci` 變成 ⚠️，而 ⚠️ 算通過**，除非加 `--strict`
   （`src/agentintern/audit/engine.py:27-28`）。
6. **有 `docker-compose.yml` 就算一鍵環境**，即使只啟動一個服務（`checks.py:80`）。
7. **預設的 `high_paths` 比對不到登入相關程式。** `**/auth/**` 比對的是目錄，比不到
   `packages/common/src/auth.ts`、`controllers/auth.js`、`libs/passportVerify.js`。
8. **issue 範本的示例是 agentintern 自己的內容**（`scaffold.py:91`、`:101`）。
9. **base branch 假設是 `main`**：`task pull --base`（`src/agentintern/cli/task.py:135`）與 `report draft --base`
   （`src/agentintern/cli/report.py:128`）的預設值、檢查 agent branch 是否領先（`src/agentintern/alm/github.py:138`）、
   eval case 的 base（`src/agentintern/evals.py:48`）與驗證員 workflow（`.github/workflows/verifier.yml:74`）。在沒有
   `main` 的 repository（例如 OpenUserJS.org），一個 routine 任務如果有 agent branch 但沒有 open PR，上述的領先檢查會
   失敗；`auto-dispatch` 沒有接這個錯誤（`src/agentintern/autodispatch.py:57`），整次執行會以錯誤結束，什麼都不派。
   這是讀程式得出的，沒有實際執行。

## 進入第二階段前缺什麼

### 三個都缺的

- **Stage S2。** repository 低於 S2 時，`classify` 把每個任務都判為 complex；高風險任務或驗收條件需要整合驗證的任務
  則要 S3（`src/agentintern/classify.py:178-185`）。`auto-dispatch` 與 `agent.yml` 都依這個判定。三個 repo 在
  `init` 之後都是 S1；各自還沒過的檢查列在下面各自的表。
- **遠端 agent 的安裝方式。** `init` 不寫任何 workflow。直接複製 `agent.yml` 也不能用：它在 Python 上跑
  `pip install -e ".[dev]"`（`:53-54`），prompt 寫死 agentintern repo、`pytest` 與 `ruff`（`:74-77`）。另需
  `CLAUDE_CODE_OAUTH_TOKEN` secret。
- **Hooks 與 report skills。** agentintern 是用自己的 `.claude/settings.json` 接上強制交報告與 deny policy，
  `init` 不寫這個檔。`plugin/` 附有同樣兩個 hook，以及 `agent.yml` prompt 要求的 `verify-report`、`blocked-report`
  skill（`:79-82`），README 寫了用 `--plugin-dir` 載入的方式；遠端 workflow 得安裝 CLI，再載入或複製它們。
  `permissions` 的 allow 與 deny 清單（`perm.settings` 檢查的就是它）仍要自己寫。
- **驗證員的安裝方式。** `verifier.yml` 等的是名為 `ci` 的 workflow（`:5`）裡名為 `test` 的 job（`:46`），用檔名
  `ci.yml` 查它的 run（`:42`），從 `pyproject.toml` 讀開發依賴（`:62`），並執行取自目標 repository 的腳本與 `verifier.md`（`:77`、`:82`）。
  `feedback.yml` 與 `ops.yml` 也是從 checkout 安裝 agentintern。
- **維護者有寫入權限的 repository**（fork 或複本），因為不對上游做任何寫入。fork 預設關閉 Issues，要先在
  [repository 設定](https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/enabling-features-for-your-repository/disabling-issues)
  開啟（預設值未確認：查不到寫明這一點的 GitHub 官方文件）。fork 裡的 workflow
  [啟用 Actions 之前不會跑](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows)，
  public repository 的 fork
  [預設停用排程 workflow](https://docs.github.com/en/actions/how-tos/manage-workflow-runs/disable-and-enable-workflows)，
  而啟用 Actions 也會一併帶上該專案自己的 workflow。
- **寫好驗收條件的任務。** fork 的 issue 是獨立的，而 `classify` 會把沒有驗收條件段落的 issue 判為 complex，不派工。
- **填好的 `CLAUDE.md` 與 `high_paths`。**
- **試用時用可撤銷的 token。** agent job 會安裝並執行目標專案的程式（含依賴），同時拿到 `CLAUDE_CODE_OAUTH_TOKEN`
  與 `contents: write`（`agent.yml:26`、`:71`），有設 `AGENTINTERN_BOT_TOKEN` 時也拿到它（`:48`）。action 有沒有
  擋住子行程讀取它們，本次沒有查證。使用可撤銷的 token，試用結束就撤銷。

### hocuspocus

| 問題 | 答案 |
|---|---|
| 遠端 agent 與驗證員 | 裝不上。需要 Node 22 以上、指定版本的 pnpm 和 Redis service。它的 CI 是 `build.yml`、名稱 `build`，workflow 名稱與檔名都對不上，兩邊不改一邊驗證員就不會啟動；改它的 CI 會達不到 #154「原有 CI 不需修改」的標準 |
| 測試怎麼跑 | `pnpm install`、`docker compose up -d`、`pnpm test`；CI 在 Node 22 與 23 做同樣的事。本次未執行 |
| Issue 從哪來 | 上游 17 個 open issue，都沒有驗收條件段落；範本是 Markdown，停用空白 issue |
| 其他 | `publish.yml` 在每次 push `main` 時跑：fork 啟用 Actions 前先停用它 |
| S2、S3 還沒過的檢查 | S2：只有 `perm.settings`（`env.devup` 報通過，但上面判定是誤判）。S3 另加：`verify.deploy`、`verify.report` |

### OpenUserJS.org

| 問題 | 答案 |
|---|---|
| 遠端 agent 與驗證員 | 裝不上。而且沒有測試 job，驗證員要等它通過才啟動 |
| 測試怎麼跑 | 沒有測試。沒有 lockfile（`package-lock.json` 寫在 `.gitignore:22`），Node `>=24.13.0 <25`，跑起應用程式需要 MongoDB 與 OAuth application。要先由人建好測試環境：低於 S2 不會派任何任務 |
| Issue 從哪來 | 上游 80 個 open issue，都沒有驗收條件段落 |
| 其他 | `manage-unlabeled-issues.yml` 會關閉並鎖住沒有 label、又不是 owner 或 member 開的新 issue；`agent-task.yml` 沒設 label。default branch 是 `master` |
| S2、S3 還沒過的檢查 | S2：`env.devup`、`verify.tests`、`perm.settings`。S3 另加：`verify.deploy`、`verify.report` |

### jev-web-analyzer

| 問題 | 答案 |
|---|---|
| 遠端 agent 與驗證員 | 裝不上。要先寫一個 CI workflow；驗證員找的是 `ci.yml`、名稱 `ci`、job 名 `test` |
| 測試怎麼跑 | `pnpm install`，再 `pnpm test`、`pnpm type-check`、`pnpm lint`、`pnpm build`。測試檔沒有讀 `AI_GATEWAY_API_KEY`；沒有金鑰能不能通過，本次未執行 |
| Issue 從哪來 | 上游 2 個 open issue，其中一個有驗收條件：少於需要的 5 個任務，得由維護者自己寫 |
| 其他 | README 已有架構與檢查指令，可直接抄進 `CLAUDE.md` |
| S2、S3 還沒過的檢查 | S2：`env.devup`、`verify.tests`、`perm.settings`。測試其實存在，所以 `verify.tests` 要在五個固定路徑之一放檔案，或修 agentintern（問題 4）。S3 另加：`verify.ci`、`verify.deploy`、`verify.report` |

## 導入時遇到的困難

把 repo 接上 agentintern 的過程中遇到的每個困難都要記：安裝、環境、補測試、CI、權限、驗證員與其他自動化。沒解決的
也要記，下次遇到同樣條件的專案，才能從有效的做法開始。步驟見
[把 agentintern 裝到別的 repo](MAINTAINER.md#把-agentintern-裝到別的-repo)。

發生當下就記，材料來自 blocked report、CI 紀錄、audit log 與你自己動手的步驟。每個 repo 在這裡開一個小節、一個困難
一列，一個 repo 一張 PR；merge 之後才開始下一個 repo。

| 條件與環節 | 現象與原因 | 試過的做法 | 有效的做法 | 下次怎麼做 |
|---|---|---|---|---|
| 語言、套件管理器、有沒有測試與 CI、default branch；環節寫名稱，例如「安裝驗證員 workflow」 | 看到什麼、為什麼；不確定就寫不確定 | 包括失敗的，以及為什麼失敗 | 最後怎麼解、花多久；沒解決寫「未解決」 | 同樣條件的專案建議先做什麼 |

- 一個 repo 做完，把同類的列合併成「遇到什麼情況 → 用什麼做法」，寫明在哪個 repo 有效。只在一個 repo 試過的要標明。
- 每個使用者都需要的做法，在開始下一個 repo 前先寫回 `README.md` 或 `MAINTAINER.md`；只有特定條件才需要的留在這裡。
- 這是公開 repo：不寫 token、個人或雇主資料，也不寫尚未修補的安全缺口細節（只寫類別）。用自己的話摘要，不貼原始
  log。要寫出其他開發者的 repo 名稱前，先問過對方。

<!-- translated-from: PILOT.md sha256:d0c484d700290491 -->
