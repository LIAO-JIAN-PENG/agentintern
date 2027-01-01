# 0009：外部 repo 怎麼裝得上（v0.4 第 3 站之前）

狀態：2026-12-27 批准（2027-01-01 之前的待決定都已定案，現有 1 題見「待決定」；事實更新到 `main` `5519f72`；完成件數與驗證員更新到 `278cfa9`）｜版本：v0.4｜相關：[0001](0001-external-repo-v0.4-entry.md)、[0006](0006-verification-loop.md)、[0007](0007-safety-premise.md)、[0008](0008-ci-evidence.md)、#154

## 摘要

目標是讓別人的 repo 裝得上遠端 agent、驗證員與紀錄。做法是提供可複製的 workflow 範本，一次裝一個 repo；範本與安裝步驟已完成，還沒在別的 repo 上跑過。順序是拋棄式 repo → hocuspocus → 一位外部開發者照文件裝 → jev → OpenUserJS.org。

OpenUserJS.org 沒有任何測試：由人在本機帶著 agent 補第一個測試，派工門檻不改；#154 只對沒有測試的 repo 放寬。

必要項目剩 34 件。20 筆紀錄的保守估計是 25，前提是已有的 17 筆都採計。

## 痛點

以下是 2026-12 盤點時的狀況。

| 誰 | 卡在哪 |
|---|---|
| 想試用的人 | `init` 只寫設定檔，沒有 workflow，文件也沒說怎麼裝 |
| 沒有測試的專案 | S2 以下一律不派工，agent 沒辦法自己生第一個測試；#154 卻要求 agent 補測試 |
| 維護者 | 升 L2 要 20 筆紀錄，只靠自己的 repo 累積很慢；也不知道換一個 codebase 還靈不靈 |

## 證據

基準：`main` `5519f72`。樣本：第一階段的 3 個公開 repo（`docs/PILOT.md`，PR #193，已 merge；盤點時的版本是 `54dd34f`）。三個都沒有實際執行過它們的程式。

- 三個 repo 在 `init` 後都是 S1。S2 以下 `classify` 一律判複雜，不會派工。
- 三個都是 JavaScript／TypeScript 專案。盤點時的 workflow 與驗證員指示寫死了 Python 和本 repo 的東西。
- 另發現的 `classify` 字串比對誤判已修（#194，PR #197）。
- **遠端 agent 最近一次真的執行是 2026-12-16**（12-27 再查仍是；12-13 起共 51 次）；`agent.yml` 在 12-21、12-22 改過。之後的 `agent/*` PR 是本機開的。
- 遠端 agent 裡 `.claude/settings.json` 的 hooks **有生效**：抽查 3 份 audit log（12-15、12-16 的執行），每份都有 PreToolUse 紀錄和一筆 `stop`、報告有效。這是舊版 hook 指令；#202 之後的新指令**還沒在遠端跑過**。
- 紀錄：GitHub 上有驗證員意見且已 merge 的 agent PR 是 **17 張**（#175、#176、#180、#183、#185、#191、#193、#197、#198、#199、#201、#203、#211、#212、#214、#217、#218；2027-01-01 更新）。維護者的決定手記（L1 紀錄）只登記到前 **5 筆**（到 12-23），後 12 筆還沒補登。

### 第 2 版之後 `main` 的變化

| 合併 | 對本文的影響 |
|---|---|
| #189（PR #191） | 前置完成。查「引用的測試存不存在」只認 Python；三個外部 repo 是 JS／TS，只有「`evidence` 要是 list」有作用（[0008](0008-ci-evidence.md)） |
| #158（PR #199）、#200（PR #201） | 分類會記任務類型（bug／feature／docs／ci），週報依類型分組。寫任務時加一行「類型：…」（T11）；「補測試」沒有自己的類型 |
| #202（PR #203） | hook 指令改了：先找 `PATH`、再找專案的 `.venv`，都沒有就只提示、照常繼續（README）。T6 要抄新版；A1 要看 audit log 確認 hooks 真的有跑 |
| #194、#195（PR #197、#198） | A4、A5 完成 |
| PR #190、#193、#196 | 0007、0008、盤點進 `main`；`init` 只寫在目標 repo 裡面。件數不變 |

`.github/**` 在 `54dd34f` 之後只有 PR #211 改過 `.github/verifier/`（環境說明已可更換）；下面「寫死的地方」其餘仍適用。

## 安裝方式

### 和「不做」與更省的做法比

| 做法 | 能算進 20 筆？ | 回答「別人裝得起來嗎」 | 回答「敢用嗎」 | 代價與風險 |
|---|---|---|---|---|
| 不做 | 沒有外部紀錄 | 不能 | 不能 | 零工；第 3 站過不了 |
| 本機派小弟、本機驗證員、手記 | 不算（已決定） | 不能 | 只能看產出品質 | 最省事；第三方程式在維護者的電腦上跑 |
| **手動複製 workflow 範本（已決定）** | 可以 | 部分：維護者自己裝；外部開發者照文件裝一次 | 可以 | 本文剩下的 34 件；三份複製品要手動同步 |
| reusable workflow（0001 原建議） | 可以 | 最接近產品該有的樣子 | 同上 | 更多工作；和 Claude GitHub App 能否並用**未確認** |

### reusable workflow 為什麼延後

- [anthropics/claude-code-action#443](https://github.com/anthropics/claude-code-action/issues/443) 仍是 open：有人回報從 reusable workflow 呼叫時，換 App token 失敗（`Workflow validation failed`），也有人回報後來可以。查過的官方文件沒寫這個情況。
- 改用 `github_token` 可以避開，但 agent 開的 PR 上 CI 會[等人核准](https://docs.github.com/en/actions/concepts/security/github_token)，repo 還要開「[允許 Actions 建立 PR](https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/enabling-features-for-your-repository/managing-github-actions-settings-for-a-repository)」（預設關）。
- 還沒裝過任何外部 repo，不知道哪些值要做成參數。

之後若要做：被呼叫的 workflow [只能縮小 caller 給的權限](https://docs.github.com/en/actions/reference/workflows-and-actions/reusing-workflow-configurations)；`secrets: inherit` 只寫明同 organization／enterprise 可用，否則[逐一傳](https://docs.github.com/en/actions/how-tos/reuse-automations/reuse-workflows)；要取自己的檔案可用 [`job.workflow_sha`](https://docs.github.com/en/actions/reference/workflows-and-actions/contexts)。

### 寫死的地方（範本要逐一處理）

範本都已完成（A2a、A2b、A2c），驗證員的環境段落也是（A3）。下表是當時的處理方式。

| 檔案 | 寫死什麼 | 範本怎麼辦 |
|---|---|---|
| `verifier.yml` | `workflows: [ci]` | 填目標 repo 的 CI 名稱，加上 `report-gate` |
| | `ci.yml/runs?head_sha=` | 用名稱查 workflow，再查同一個 commit 最新一次的 run；不管由 CI 還是 `report-gate` 觸發，都這樣查，測試 job 在 CI 那次 run 裡找（A2b） |
| | job 名稱要是 `test` | 改成參數 |
| | 讀 `trusted/pyproject.toml` 裝開發依賴、Python 3.12 | 改成下一節的安裝步驟與 runtime |
| | `git branch -f main …origin/main` | 讀 default branch（本機分支仍叫 `main`） |
| | `trusted/` 是本 repo，裡面才有驗證員檔案 | 改 checkout agentintern 固定的 SHA |
| | `comment` job 從 checkout `pip install .` | 改裝固定 SHA 的 agentintern |
| 驗證員 `prompt.md` | `PYTHONPATH=repo/src`、`python`／`pytest`／`ruff`、`tests/test_version.py` | 環境段落改由各 repo 提供（A3） |
| `run.sh` | 讀 `plugin/agents/verifier.md` | 不用改，checkout 整個 agentintern 就讀得到 |
| `agent.yml` | 三處從 checkout 安裝 agentintern、Python 3.12 | 改裝固定 SHA；runtime 改參數 |
| | prompt 寫 agentintern、`pytest`、`ruff` | 改讀 `CLAUDE.md` 的指令 |
| `ci.yml` 的 `report-gate` | `pip install -e .` | 另開一個 `report-gate.yml`，不動目標 repo 的 CI；要監聽 PR 的 `edited`，補上報告才會重跑 |
| 驗證員的啟動條件 | 現在 `report-gate` 是 `ci` 的一個 job，報告不合格時 `ci` 不算成功，驗證員不會跑 | 拆開後 CI 綠就會觸發。`verifier.yml` 範本要改成 CI 與報告都合格才審，補上報告後要能再觸發，同一個 commit 仍只審一次 |
| `verify-report` skill | `git diff --stat origin/main...HEAD` | 改讀 default branch（併入 A2a） |

agent 的 hooks 放在目標 repo 的 `.claude/settings.json`（和本 repo 相同、已知有生效）。範本只從固定的 commit 帶入 `verify-report`、`blocked-report` 兩個 skill（`--plugin-dir`，經 `claude-code-action` **未實測**），不帶 plugin 的 hooks。

### 依賴怎麼進到驗證員的工作目錄

事實：

- `run.sh` 只擋 `curl`、`wget`、`git push` 這三個指令，沒有網路層的限制；`prompt.md` 寫的是「連不到 GitHub」，做法是 `gh`、`claude` 換成假的、移除 `origin`。
- `run.sh` 設了 `CLAUDE_CODE_SUBPROCESS_ENV_SCRUB=1`。PR #168 實測：這會讓指令在 runner 上進沙箱，少裝沙箱工具時一個指令都跑不了。
- 官方文件說[沙箱預設不開](https://code.claude.com/docs/en/sandboxing)，沒寫這個變數會開它，和實測不一致。所以**沙箱裡能不能連外、能不能連本機服務：未確認**。

因此不靠驗證員自己安裝。`verifier.yml` 範本加一個獨立步驟，放在 checkout PR **之後**、拿模型 token **之前**：

1. 在 container 裡執行，只掛 `work/repo`（`.git` 唯讀），不給任何 secret。
2. 有 lockfile 用 `pnpm install --frozen-lockfile --ignore-scripts`；OpenUserJS.org 沒有 lockfile，用 `npm install --ignore-scripts`。

風險：`--ignore-scripts` 擋不住全部，PR 改過的套件管理器設定檔仍可能在安裝時執行程式。這就是要放進 container 的原因：直接在 runner 上跑的話，它可以改掉下一步（有 token）要用的檔案或環境。需要 install script 才能跑測試的套件，只在 container 裡開。agent job 用同一個安裝步驟。

### 副本用私有的（已決定）

用[不經 fork 的複製](https://docs.github.com/en/repositories/creating-and-managing-repositories/duplicating-a-repository)。外人看不到，也沒有上游關聯可以誤送 PR。代價：Actions 有[每月額度](https://docs.github.com/en/billing/concepts/product-billing/github-actions)，沒綁付款方式時用完就停；結果要寫進 `docs/PILOT.md` 別人才看得到。私有副本能不能設必過檢查（看方案）：**未確認**。

### 身分限制

- 驗證員只保留 `claude[bot]`、`github-actions[bot]` 和 repo 成員的留言，其他 bot 的內容會被清空。所以 agent 用 Claude GitHub App，`agent_login` 填 `claude[bot]`。
- 若改用 machine user 當 agent、並用它的 token 發留言，`classify` 與用量紀錄不會被採計。試跑不用 machine user、不放 PAT。

## 沒有測試的專案怎麼開始（OpenUserJS.org）

### 問題在哪

門檻本身有道理：沒有測試，agent 無法自己驗證，驗證員也沒有東西可跑。矛盾在於沒有任何流程說「第一個測試誰寫、怎麼算數」，而 #154 又要求 agent 補上它。

### 做法比較

| 做法 | 改 agentintern | 回答「agent 能不能先安全地補測試」 | 代價與風險 |
|---|---|---|---|
| 0 不做，只記「停在 S1」 | 不改 | 不能 | 零工；第三類沒有任何實跑 |
| 甲 維護者手寫最小測試 | 不改 | 不能，最難的一步是人做的 | 快；等於叫使用者「先自己寫測試再來」 |
| **乙 人在本機帶 agent 補（`task pull`，已決定）** | 只補文件 | 能，在人看著的情況下 | 要人全程在場；第三方程式在本機跑，要放進容器或 VM |
| 丙 「補缺口」任務在 S1 就能派，一定要人看程式碼 | 改 `classify`、標籤、workflow 範本、測試 | 能，agent 自己做 | 放寬信任門檻；agent 可能寫出永遠會過的測試 |

**採用乙，不改派工門檻**（user 2026-12-25 決定）。門檻的意思是「沒有自動驗證時要有人在場」，乙正好符合，用的也是現有功能。依讀程式，`task pull` 不檢查 stage、`--base master` 可指定分支、`agent/*` 上的 PR 會觸發驗證員（**未實測**）。之後要不要重談丙，看乙的結果：人從頭到尾只按同意、沒修任何東西，丙才值得談。

丙如果之後要做，至少要：只有維護者能貼的標籤；只准改測試與環境檔；一定人看程式碼；repo 到 S2 之後失效。

### 第一個測試環境的最小範圍

| 東西 | 第一個測試要不要 |
|---|---|
| Node 24、`npm install --ignore-scripts` | 要 |
| `.git`（`libs/debug.js` 用它讀版本） | 要 |
| MongoDB、GitHub OAuth app、`keys/` 憑證 | **不要** |
| 把整個網站跑起來 | 不做 |

- 目標是 `libs/helpers.js` 的純函式（網址、編碼、數值範圍、檔名）；`libs/markdown.js` 的 `renderMd` 也不碰資料庫。
- 用 Node 內建的 `node:test`，不加新依賴。
- 起步 PR 只准動：`test/`、`package.json` 的 `scripts.test`、環境 script。
- CI 由維護者先寫好，跑 `npm test`（不加 `--if-present`，免得沒有測試也算通過）。
- 環境 script 只準備測試環境，不啟動網站，並在 `CLAUDE.md` 寫清楚。
- **未確認**：這個 repo 故意不留 lockfile，有幾個依賴直接抓 git；Node 24 上裝不裝得起來沒試過。

### 驗證員沒有測試可跑時怎麼判

| 情況 | 驗證員要做的 | 判定 |
|---|---|---|
| 起步 PR | 從乾淨的 checkout 跑測試指令；在拋棄副本裡把被測的行為改壞；確認沒動產品程式 | 跑不起來，或改壞了測試仍通過：退回 |
| 之後的 PR 改到沒有測試的程式 | 在 `scratch/` 寫探針呼叫那段程式 | 探針跑得起來就照結果 |
| 模組要有資料庫才載得進來 | 不猜 | 退回，寫明「無法驗證」 |

不用改輸出格式，加進驗證員指示（A3）。「無法驗證」和「找到真的問題」在外部紀錄裡分開記，免得混進 L2 的退回同意率。

起步 PR 不能只靠驗證員：**維護者親手把 2–3 處行為改壞，確認測試失敗，結果記在 PR。**

## token 和第三方程式在同一個 job

官方說得很直接：agent 跑的安裝與測試指令，是在[帶著 workflow token 的 job](https://github.com/anthropics/claude-code-action/blob/main/docs/security.md) 裡執行，而且這不是沙箱。這個風險**消不掉**，只能限制損失。

1. 試跑專用的 Claude token，跑完撤銷（撤銷方式**未確認**）；不放任何 PAT。
2. 私有副本，只有維護者能觸發。
3. 驗證員沿用 [`CLAUDE_CODE_SUBPROCESS_ENV_SCRUB=1`](https://code.claude.com/docs/en/env-vars)（保留 GitHub token）。agent job **預設不加**：它可能讓指令進沙箱，擋掉 `git push` 或本機服務；A1 試過能用才加。
4. 安裝依賴放進不帶 secret 的 container；checkout 不留憑證。
5. job 只給需要的權限；驗證員維持唯讀，寫留言的是另一個 job。

剩下的風險：第三方依賴若有惡意，仍可能拿到該次 run 的 token。在 CI 裡，損失上限是那個副本 repo 與一支 token；token 要能撤銷才算數，由 A1 確認。在本機跑時不適用這個上限，所以起步任務一定要在容器或 VM 裡做，不放個人的 `gh` 登入。

## 件數

目標：三個 repo 都能派出第一個任務、驗證員能留意見、紀錄能算進 20 筆。

**前置（本文不新增）都完成了**：第 1 站安全前提（#184、#187、#188）、#189（PR #191）、#158（PR #199）、盤點（PR #193）。#154 寫的第二階段前置（v0.2 發版、#189、#158、#159）也都完成。

### agentintern（一次性，原 8 件，剩 1 件）

| # | 事 | 狀態／改哪 |
|---|---|---|
| A1 | 在拋棄式 repo 試跑一次完整流程 | 不改程式 |
| A2a | `agent.yml` 範本（3 個 job）；`verify-report` skill 改讀 default branch | 完成（#207，PR #214） |
| A2b | `verifier.yml` 範本（2 個 job，含安裝步驟；CI 與報告都合格才審） | 完成（#209，PR #217） |
| A2c | `report-gate.yml` 範本 | 完成（#208，PR #212） |
| A3 | 驗證員：環境段落各 repo 可換；沒有測試時的判法 | 完成（#206，PR #211）；只供參考，見下 |
| A4 | `classify` 誤判 | 完成（#194，PR #197） |
| A5 | 找不到放在原始碼旁的測試 | 完成（#195，PR #198） |
| A6 | 寫安裝步驟與起步路徑 | 完成（#210，PR #218）；README、MAINTAINER、PILOT（中英） |

agentintern 自己的 `.github/workflows/**` 不用改。A3 會改變驗證員的行為，改完照 #151 手動重考過，沒有達到原本的及格線（舊題 11 個缺陷抓到 6 個，至少要 8；沒考過的 3 個都沒抓到）；換回原指示也沒有比較好（只比了 4 題漏掉的，每種做法各跑 1 次），所以沒有退回。user 2026-12-28 決定仍上線，維持只當輔助（L1）：驗證員說「可以 merge」不能代替人看程式碼。成績在 PR #211。

### 目標 repo

每個 repo 都要的 10 件：

| # | 事 |
|---|---|
| T1 | 建私有副本，固定在盤點的 commit |
| T2 | 開 Issues 與 Actions；停掉會發版或自動關 issue 的既有 workflow |
| T3 | 安裝 Claude GitHub App |
| T4 | 放 `CLAUDE_CODE_OAUTH_TOKEN` |
| T5 | `init`，填 `CLAUDE.md` 與 `config.toml`（`agent_login = "claude[bot]"`、`high_paths`） |
| T6 | `.claude/settings.json` 的 permissions **與 hooks**（抄 #202 之後的指令） |
| T7 | 一鍵準備環境的 script |
| T8 | `agentintern labels sync` |
| T9 | 放 `agent.yml`、`verifier.yml`、`report-gate.yml`（目標 repo 的 `.github/workflows/**`） |
| T11 | 寫任務（5 個有驗收條件；沒有測試的 repo 3 到 5 個）。上游 issue 的文字不直接貼進來，由維護者改寫成自己的驗收條件，避免夾帶指示。每個任務加一行「類型：…」 |

額外：T10 寫 CI（jev、OpenUserJS.org，也在 `.github/workflows/**`）；T0 起步任務（OpenUserJS.org）。

| | hocuspocus | jev | OpenUserJS.org | 合計 |
|---|---|---|---|---|
| 目標 repo 件數 | 10 | 11 | 12 | 33 |

加上 agentintern 剩下的 1 件（A1），**合計剩 34 件**（原 41 件，A2 到 A6 都已完成）。

**可省**：reusable workflow、`feedback.yml`、`ops.yml`、`pages.yml`、kind、auto-dispatch。

### 「每個任務都有 report」靠什麼

| 層 | 做什麼 | 限制 |
|---|---|---|
| Stop hook | 結束前沒有合格的報告檔就擋 | 只擋一次；只看檔案在不在、格式對不對 |
| `block-without-report` | 執行結束仍在進行中，標成 blocked | 留的是失敗紀錄，不是報告 |
| `report-gate` | PR 說明沒有合格報告就亮紅燈 | 沒有 PR 就不會跑；沒設必過檢查時只是提示 |

三層都留著，不改標準。算法：issue 上有 verify 或 blocked report 才算有；只有「執行失敗」留言的算沒有。

### PILOT 的 9 個問題

| 問題 | 處理 |
|---|---|
| 4 測試放在原始碼旁找不到 | 已修（#195，PR #198；沒在 jev 副本上重跑 `audit`） |
| 7 `high_paths` 漏掉登入程式 | 每個 repo 手填（T5） |
| 9 寫死 `main` | 範本自己讀 default branch，本機指令用 `--base`；`verify-report` skill 裡的 `origin/main` 已改（A2a） |
| 1、2、3、5、6、8 | 不修。試跑時 `CLAUDE.md` 與環境 script 都是人填的 |

## 各 repo 跑得到 5 個任務嗎

判準：(1) 已經有一個不需要外部帳號或 secret 的測試指令；(2) 湊得到 5 個可自動驗收、不碰高風險路徑、不需要瀏覽器或部署的任務（三個都沒過 `verify.deploy`，到不了 S3）；(3) 升到 S2 只新增設定、文件與環境 script。

| repo | 1 | 2 | 3 | 結論 |
|---|---|---|---|---|
| hocuspocus | 有指令（未執行） | 上游候選多半已有人處理（見下），要自己寫 | 預期可以 | 直接做，任務都是自己寫的 |
| jev | 有指令（未執行） | 上游只有 2 個 open issue（#4、#12），要自己寫至少 3 個 | #195 已修，依讀程式預期可以 | 直接做，任務多是自己寫的 |
| OpenUserJS.org | 沒有 | 上游很難湊到 5 個 | 起步任務之後才行 | 先走起步路徑；湊不到 5 個照放寬標準（至少 3 個） |

- hocuspocus 原列的 5 個上游候選（2027-01-01 再查）：#1168、#1167、#1234、#1259 都已有 open PR，#1167 還要 Redis；#1181 大部分已修好。改成自己寫任務：agent 已起草，等維護者確認，還沒實跑。
- OpenUserJS.org 抽看的候選：#735（不碰資料庫，但做法仍在討論）；#803、#1958 的程式多半會連帶載入資料庫模型，能不能測**未確認**；#819 要資料庫 migration、#1971 要瀏覽器、#2036 要跑起整個網站，排除。
- 自己寫的任務只能驗證流程，不能拿來推估效益；hocuspocus 的任務全部屬於這種。

## OpenUserJS.org 的成功標準

**起步任務（單獨計數，不算在 5 個裡）**

- 乾淨的 checkout 跑 `npm test` 通過，CI 也通過。
- 沒有改產品程式。
- 維護者親手改壞 2–3 處，測試都會失敗，記在 PR。
- 人看過每一行才 merge。
- 記下人介入幾次、改了什麼、花多久。
- 「一個工作天內完成第一個 accepted 任務」從 `init` 算到起步任務；第一個一般任務的時間另外記。
- #154 要的「至少 1 項缺口由 agent 補上測試」，可由起步任務達成。
- 不算進 20 筆：人參與了實作，事後的判斷不獨立。

**之後的任務**（放寬標準，user 2026-12-27 決定）

- 至少 3 個可驗收的任務，最多 5 個。「可驗收」指派出時就寫好能自動檢查的驗收條件，不是指最後有做成；受阻的也算在這 3 個裡。上游 issue 優先，不夠才自己寫「補測試」任務；自己寫的也算，和上游 issue 分開列（user 2026-12-25 決定）。
- 過半一次通過：

| 任務數 | 至少幾個一次通過 |
|---|---|
| 3 | 2 |
| 4 | 3 |
| 5 | 3 |

- 分母是派出去的任務，受阻的算在分母、不算通過。`weekly` 的一次通過率只算已驗收的任務，所以 `docs/PILOT.md` 要另外寫分子與分母。
- 共同標準另外兩條（維護者不必自己修改 agent 的程式；只看摘要與關鍵修改能決定 merge）照同一張表（user 2026-12-27 決定）。分母是派出的任務，受阻或沒有 PR 的不算達到。
- 沒做成的每個寫明原因（要 MongoDB／OAuth／瀏覽器／做法未定／裝不起來），記進 `docs/PILOT.md`。不用沒意義的任務湊。
- 起步任務沒通過，或可驗收的任務不到 3 個：這一類未達標，不進 v0.4。

**#154 怎麼改的**

#154 已於 2026-12-27 照本節改好（舊系統那一條與導入困難的紀錄），全文以 #154 為準，這裡不再重複。

`docs/ROADMAP.md` 第 3 站與 [0006](0006-verification-loop.md) 已在 PR #204 改好。

## 分步順序

一次只跑一個 repo。從拋棄式 repo 開始，每跑完一個 repo 先整理好導入困難的紀錄（下面「導入困難怎麼記」）才開始下一個；6a 到 6b 是同一個 repo，不用停。

| 步 | 做什麼 | 停損 |
|---|---|---|
| 0 | 前置與方向（已完成） | — |
| 1 | A2、A3、A6（已完成） | 原訂驗證員重考不及格就退回原指示；結果不及格，但在 4 題的比對裡退回沒有比較好，仍上線並維持只當輔助（user 2026-12-28 決定） |
| 2 | A1：拋棄式 repo（下面的規格） | 一個工作天跑不通，改試 `github_token`；仍不通就停下來重寫本文 |
| 3 | hocuspocus | 一個工作天內沒有第一個 accepted 任務，或 5 個任務一次通過不到 3 個：停下來修 |
| 4 | 一位外部開發者照文件，用自己的 repo 或拋棄式 repo 與自己的 token 裝一次 | 要讀原始碼才裝得起來：回到 A6，過了才往下 |
| 5 | jev | 同步 3；另量 `init` 到第一次派出是否 2 小時內 |
| 6a | OpenUserJS.org 起步任務（判準照「成功標準」，看到結果後不改） | 一個工作天內 CI 的 `npm test` 沒通過：記下原因，不做 6b，這一類未達標 |
| 6b | OpenUserJS.org 一般任務（3 到 5 個） | 前 3 個一次通過不到 2 個：停下來修，修好再繼續；這不等於未達標，達標與否看全部派出的任務。例外：前 3 個都沒通過時，5 個最多只剩 2 個，已經未達標 |

步 3 之後回頭看範本在不同 repo 的差異，再決定要不要做 reusable workflow。

### A1 的拋棄式 repo

極小的 pnpm 專案（有一個依賴、幾個測試），default branch 是 `master`，CI 檔名不是 `ci.yml`、job 名不是 `test`。用 Python 或沿用本 repo 的命名會測不到真正的風險。npm（OpenUserJS.org 用的）這一輪沒測到。

要確認：

- 「派工 → PR → CI → 驗證員意見 → report-gate」走完。
- 目前版本的 `agent.yml` 能跑、skills 找得到、hooks 有生效（看 audit log，沒報錯不算）；範本不帶 plugin 的 hooks，所以不會重複載入；仍要看 audit log 確認每次工具呼叫只有一筆紀錄，且 `agentintern log verify` 通過。
- 驗證員的沙箱裡跑得了測試、改得壞再跑；能否連外（用 `node` 或套件管理器測，`curl` 本來就被擋）、能否連本機服務（hocuspocus 要 Redis）。
- agent job 加 `ENV_SCRUB` 後還能不能 `git push`。
- PR 漏了報告時驗證員不會先審；補上報告後會審。
- 試跑 token 撤銷後確實失效。
- 量每張 PR 的 Actions 分鐘與模型花費。

## 導入困難怎麼記

目的：之後導入新產品時，能依專案的條件查到最合適的做法，不必重新摸索。現在的 `docs/PILOT.md` 只記「發現了什麼問題」，沒有記試過什麼、最後怎麼解。

**記什麼**：把原本的 repo 接上 agentintern 的過程中遇到的每個困難，包含安裝、環境、補測試、CI、權限、驗證員與其他自動化。沒解決的也要記。

| 欄位 | 寫什麼 |
|---|---|
| 條件與環節 | 語言、套件管理器、有沒有測試與 CI、default branch 等；卡在哪個環節，寫名稱（例如「安裝驗證員 workflow」「執行任務」），本文的 A、T 編號只放括號補充 |
| 現象與原因 | 看到什麼、為什麼；還不確定就寫不確定 |
| 試過的做法 | 包括失敗的，以及為什麼失敗 |
| 有效的做法 | 最後怎麼解、花多久；沒解決就寫「未解決」 |
| 下次怎麼做 | 遇到同樣條件的專案，建議先做什麼 |

**怎麼用**

1. 當下就記，不等跑完再回想。材料來自 blocked report、CI 紀錄、audit log 與維護者自己動手的步驟。
2. 每個 repo 跑完，把同類的合併成「遇到什麼情況 → 用什麼做法」的對照表，附上在哪個 repo 有效。只在一個 repo 試過的要標明。
3. 一般使用者裝的時候也需要的做法，先寫回 README 與 MAINTAINER，才開始下一個 repo。這樣「只照 README 與 MAINTAINER 操作」的標準不變；只在特定條件才用得到的留在對照表。
4. 下一個 repo 先照更新後的文件與對照表做，並記下哪些有用、哪些不適用。用到只寫在對照表的做法時，記成「文件沒寫到的步驟」。步 4 的外部開發者只給 README 與 MAINTAINER，不給對照表，測的是文件本身夠不夠。
5. 能由範本、`init` 或文件直接解決的，過 issue-gate 後才開 issue；不是每筆都變成 issue。

**寫在哪**：`docs/PILOT.md` 與 `docs/zh-tw/PILOT.md`，每個 repo 一張 PR；「整理好」指這張 PR 已 merge。這是公開 repo，不寫 token、個人資料、雇主資訊，也不寫尚未修補的安全缺口細節（只列類別，細節由維護者保存）。用自己的話摘要，不貼原始 log（audit log 會留下指令原文）。外部開發者的 repo 名稱與內容，先問過對方才寫。

這是每個 repo 跑完的收尾工作，不另外算進 34 件。

## 20 筆夠不夠

只有開在 `agent/*`、CI 通過、拿到驗證員意見、維護者做了決定的 PR 才算。被擋住的任務沒有 PR，不算。

| 來源 | 保守 | 樂觀 |
|---|---|---|
| 現在（有驗證員意見、已 merge；含 A2、A3、A6 的 5 張） | 17 | 17 |
| 外部 | 8（hocuspocus 4、jev 4、OpenUserJS.org 0） | 12（5、5、2） |
| 合計 | **25** | **29** |

17 筆都採計時，保守估計比 20 多 5 筆。外部保守值假設 hocuspocus 和 jev 各有 1 個任務受阻（沒有特定是哪個，只是留一個失敗的空間）、OpenUserJS.org 起步後沒有做成任何任務（這時第三類也未達標）。

「現在」的 17 筆裡有 12 筆手記還沒登記，事後補登算不算也還沒定。升 L2 時要逐筆對回（[0007](0007-safety-premise.md)）；有不採計的就從兩欄扣掉，12 筆全部不採計是 13／17，都不到 20。要留餘裕就在外部 repo 多排任務。

## 維護者要親手做的事

1. 把放寬後的文字貼進 #154（2026-12-27 已完成）。
2. 授權建立拋棄式 repo 與副本（會在 GitHub 寫入）。
3. 在每個副本安裝 Claude GitHub App（需要 repo admin）。
4. 產生試跑專用 token（`claude setup-token`）、放 secret、結束後撤銷。
5. 停掉副本裡的發版與自動關 issue workflow。
6. 看過範本與每個副本的 workflow（code review）。
7. 做 OpenUserJS.org 的起步任務：在容器或 VM 裡帶 agent（不放個人的 `gh` 登入；`task pull`、push、開 PR 在容器外做）、看每一行、親手改壞 2–3 處。
8. 改寫任務的驗收條件；每張 PR 先記自己的判斷，再看驗證員意見，然後決定 merge。
9. 找 3 位開發者回答「為什麼不敢用」，其中 1 位在步 4 試裝。
10. 遇到困難當下就記；每個 repo 跑完看過整理好的對照表，再決定開始下一個。

## 不做什麼

- reusable workflow、自動升級、自動派工、CI 失敗自動重試。
- 把 OpenUserJS.org 整個網站跑起來、替它建 MongoDB 或 OAuth 環境。
- ADO、GitLab、離線模式。
- 對上游 repo 做任何寫入。
- 自動退回（L2）。

## 怎樣算成功

沿用 #154，加上安裝本身：

- 三個 repo 都派出第一個任務，每張 CI 通過的 agent PR 都有驗證員意見。
- 只照 README 與 MAINTAINER 操作，一個工作天內完成第一個 accepted 任務。
- 外部開發者照文件裝成功一次。
- 每個任務都有 verify report 或 blocked report。
- hocuspocus、jev 各 5 個任務至少 3 個一次通過（標準不變）。
- OpenUserJS.org：起步任務通過；之後至少 3 個可驗收的任務、過半一次通過；「維護者不必自己修改 agent 的程式」「只看摘要與關鍵修改能決定 merge」也要過半（受阻或沒有 PR 的不算達到）；沒做成的每個寫明原因，記進 `docs/PILOT.md`。
- hocuspocus 原有的 CI 一行不改。
- 外部紀錄和本 repo 的分開列出。
- 導入遇到的困難都有紀錄；jev 與 OpenUserJS.org 開始時先照更新後的文件與對照表做，並記下哪些有用、哪些不適用。
- 沒有未經同意的 merge、沒有寫到上游、沒有 token 外流。

數字是起點；5 個任務只看得出明顯失敗。

## 已決定

| # | 決定 | 日期 |
|---|---|---|
| 1 | 安裝方式：先用可複製的範本，跑通一個再決定要不要 reusable workflow | 2026-12-24（維護者） |
| 2 | OpenUserJS.org 不換掉：沒有測試也是一種真實情況 | 2026-12-24（維護者） |
| 3 | 副本用私有的 | 2026-12-24（維護者） |
| 4 | 本機驗證員的紀錄不算進 20 筆，分開列 | 2026-12-24（維護者） |
| 5 | 沒有測試的 repo：人在本機帶 agent 補第一個測試，不改派工門檻 | 2026-12-25（user） |
| 6 | 自己寫的「補測試」任務算在 5 個裡，和上游 issue 分開列 | 2026-12-25（user） |
| 7 | 只對沒有測試的 repo 放寬 #154：起步任務通過；之後至少 3 個可驗收的任務；過半一次通過；沒做成的每個寫明原因，記進 PILOT。另外兩類標準不變 | 2026-12-27（user） |
| 8 | 任務少於 5 個時，#154 另外兩條（維護者不必自己修改 agent 的程式；只看摘要與關鍵修改能決定 merge）也用過半：3 個任務至少 2 個、4 個至少 3 個、5 個至少 3 個。分母是派出的任務，受阻或沒有 PR 的不算達到。只適用沒有測試的 repo | 2026-12-27（user） |
| 9 | 第三方 repo 上遇到的困難全部要記錄，讓之後導入新產品時找得到最合適的做法；整理好才開始下一個 repo | 2026-12-27（user） |
| 10 | 驗證員重考沒過原本的及格線，仍帶著新指示上線，維持只當輔助（L1）；它說「可以 merge」不能代替人看程式碼 | 2026-12-28（user） |

## 待決定

1. 維護者事後才補登的 L1 紀錄算不算？影響 12 筆：全部不採計時，合計是 13／17，不到 20。

## 審查紀錄

第 1 輪（2026-12-24，維護者）：

| 意見 | 處理 |
|---|---|
| 安裝方式、副本、紀錄三題照建議 | 採用，列入「已決定」 |
| 不換掉 OpenUserJS.org | 採用：改列為第三類的正題 |

第 2 輪（2026-12-24，獨立審查：實作者、外部使用者、反對者；結論「先改再給」）：

| 意見 | 處理 |
|---|---|
| 1 驗證員沒有裝依賴的路徑 | 採用，加 container 安裝步驟。「無網路」查證：只限 GitHub、寫在指示裡；沙箱是否另外擋網路未確認 |
| 2 A1 要用 npm／pnpm、`master`、CI 不叫 `ci.yml` | 採用 |
| 3 寫死的地方沒列全 | 採用，逐一列表；另補上兩個 workflow 從 checkout 安裝 agentintern。A2 拆成三件 |
| 4 report-gate 列可省，卻要每個任務有 report | 採用「範本帶上」。Stop hook 查證：遠端有生效 |
| 5 外部 15 筆太樂觀 | 採用，改列保守與樂觀 |
| 6 外部開發者放太晚 | 採用，移到 hocuspocus 之後 |
| 7 起步測試不能只靠驗證員判斷 | 採用，維護者親手改壞 2–3 處 |
| 8 第 3 題 A 是放寬標準 | 採用，改寫題目 |
| 9 沒證據的句子要標；紀錄依據要寫清楚 | 採用 |
| 11 上游 issue 文字不直接貼進任務 | 採用（T11） |
| 12 A1 量分鐘與花費 | 採用 |
| 13 身分限制 | 採用，新增「身分限制」 |

第 3 輪（user 決定與事實更新）：

| 意見 | 處理 |
|---|---|
| 沒有測試的 repo 起步選 A（2026-12-25） | 列入「已決定」 |
| 自己寫的任務算在 5 個裡（2026-12-25） | 列入「已決定」 |
| 只對沒有測試的 repo 放寬 #154（2026-12-27） | 列入「已決定」；改成功標準、分步順序、#154 貼上用的全文 |
| #154 另外兩條共同標準在任務少於 5 個時怎麼算：也用過半（2026-12-27） | 列入「已決定」第 8 列；成功標準與貼上用的全文同步 |
| 對照 `main` `5519f72` 與 `gh` 更新事實（2026-12-27） | 前置完成；剩 39 件；紀錄 5 → 12 筆（手記登記 5）；20 筆估算改 20／29；補上 #189、#200、#202 的影響 |
| 批准整份（2026-12-27，user） | 狀態改為已批准；同一張 PR 更新 ROADMAP 第 3 站與 0006 |

第 4 輪（2026-12-27，PR #204 的獨立程式與安全審查；都通過，發現皆低）：

| 意見 | 處理 |
|---|---|
| 拆出 `report-gate.yml` 會改變驗證員的啟動條件 | 採用，寫進「寫死的地方」與 A1 |
| 「沒有網路限制」不準確：`run.sh` 擋 `curl`、`wget` | 採用 |
| `verify-report` skill 寫死 `origin/main` | 採用，併入 A2a |
| 貼進 #154 的文字漏了「第一個 accepted 任務」的算法 | 採用 |
| 「可驗收的任務」沒有定義；6b 的停下來修是否等於未達標 | 採用，補定義；門檻不變 |
| hooks 可能重複載入 | 採用，A1 確認 |
| 外部保守值 8 筆推不出來 | 採用，寫明 jev 的假設；數字不變 |
| 第 2 輪少了第 10 點；0001 仍建議 reusable workflow | 第 10 點的內容沒有留在本文，查不到就不補寫；0001 加註 |
| 本機跑第三方程式的防護沒寫進步驟 | 採用，寫進維護者的事與 #154 的文字 |
| token 能否撤銷還沒確認 | 採用，A1 確認 |

第 5 輪（2026-12-27，PR #204 的複查；都通過，發現皆低）：

| 意見 | 處理 |
|---|---|
| 新的啟動條件和同表的 run 查法對不上 | 採用 |
| 6b「不等於未達標」有例外 | 採用 |
| 件數表沒提新加的兩件事 | 採用，件數不變 |
| 沒說 `task pull` 和開 PR 在哪裡做 | 採用 |

第 6 輪（2026-12-27，user 的新要求）：

| 意見 | 處理 |
|---|---|
| 第三方 repo 上遇到的困難都要記錄，之後導入新產品時才找得到最合適的做法 | 採用：新增「導入困難怎麼記」、列入「已決定」第 9 列，#154 同步更新 |
| #154 已照本文改好 | 拿掉貼上用的全文，避免兩份各自分岔 |
| 件數表 A2b、A2c 的「同上」會被讀成也要改 skill（PR #204 複查） | 採用，寫明位置 |

第 7 輪（2026-12-27，PR #205 的獨立程式與安全審查；都通過，發現皆低）：

| 意見 | 處理 |
|---|---|
| 「先照對照表做」和「只照 README 與 MAINTAINER 操作」衝突 | 採用：有效的做法先寫回那兩份文件，標準不放寬；步 4 不給對照表 |
| 「整理好」卡在每步還是每個 repo，說法不同 | 採用：統一成每個 repo，指紀錄的 PR 已 merge |
| 用 A／T 編號標環節，之後查表的人看不懂 | 採用，改寫環節名稱 |
| 起步任務可達成「由 agent 補上測試」，本文找不到了 | 採用，補回 |
| 外部開發者自己的 repo 與原始 log 可能外流 | 採用 |

第 8 輪（2026-12-28，#206 到 #208 完成後更新事實）：

| 意見 | 處理 |
|---|---|
| A2a、A2c、A3 已完成 | 件數 39 → 36；「20 筆夠不夠」的數字沒有重算 |
| 驗證員重考不及格（user 決定） | 仍上線，維持只當輔助（L1）；列入「已決定」第 10 列，步 1 的停損照實改寫，0006 加註 |

第 9 輪（2027-01-01，#209、#210 完成後更新事實）：

| 意見 | 處理 |
|---|---|
| A2b、A6 已完成 | 件數 36 → 34，agentintern 只剩 A1（拋棄式 repo 試跑）；「20 筆夠不夠」的數字沒有重算 |
| 「寫死的地方」說用觸發那次 run 的 workflow id，和做出來的範本不同 | 改成實際做法：用名稱查 workflow，所以 CI 的 workflow 名稱不能和別的重複 |

第 10 輪（2027-01-01，#219 審查意見與 hocuspocus 候選複查）：

| 意見 | 處理 |
|---|---|
| A2、A3、A6 做完後，「20 筆夠不夠」還是預估 | 5 張 PR 都有驗證員意見且已 merge，併入「現在」：12 → 17；合計 20／29 → 25／29 |
| 「寫死的地方」有幾列沒標完成，會被當成還沒做 | 表格前加一句範本都已完成，拿掉各列的「已完成」 |
| hocuspocus 的上游候選過時 | 4 個已有 open PR、1 個大部分已修，改成自己寫（agent 起草、維護者確認） |
| 事後補登算不算還沒定，卻沒列在「待決定」 | 加進「待決定」 |
