# 維護者指南

[English](../MAINTAINER.md) | **繁體中文**

維護者如何手動修改 repo、查看線上版本，以及調整 auto-dispatch——還有如何
[把 agentintern 裝到別的 repo](#把-agentintern-裝到別的-repo)。

## 人工修改

Agent 的工作放在 `agent/<issue>-<slug>` branch。人工修改不需要走這條路：branch 名稱**不是** `agent/` 開頭時，
**不需要 verify report**，report gate 不會套用。CI 與 review 仍然照常進行。

兩種做法：

1. **GitHub 網頁**：直接在網頁編輯檔案，選「Create a new branch and start a pull request」開 PR。
   適合 typo、文件小修這類小改動。
2. **獨立 worktree**：不動你原本的 checkout，也不影響正在跑的 agent session：

   ```bash
   git fetch origin
   git worktree add ../agentintern-fix -b fix/short-name origin/main
   cd ../agentintern-fix
   # 修改、測試、commit、push、開 PR
   git worktree remove ../agentintern-fix   # merge 之後
   ```

一律從 `origin/main` 開 branch，一個 PR 只做一件事，commit message 要帶 issue 編號（`#12`）。

## 查看線上版本

agent 與 CI 跑的是 `main`；release tag 是某個時間點的快照，可能落後 `main`。想看目前的 `main` 又不想動到工作中的
branch，可以固定一個追蹤 `origin/main` 的 detached worktree：

```bash
git fetch origin
git worktree add --detach ../agentintern-live origin/main
```

想再看一次時更新它：

```bash
git -C ../agentintern-live fetch origin
git -C ../agentintern-live checkout --detach origin/main
```

在那裡發現問題要修時，從同一個 commit 開修正 branch，再 push 並開 PR：

```bash
cd ../agentintern-live
git switch -c fix/short-name
```

（之後用 `git switch --detach origin/main` 即可回到追蹤狀態。）

**Release tag 與 `main` 的差別**：像 `v0.1.0` 這樣的 tag（見 Releases 頁面）固定在發佈當下的 commit；
`main` 會隨 PR merge 持續前進。要看某個 release：`git worktree add --detach ../agentintern-v0.1.0 v0.1.0`。

## 調整 auto-dispatch

兩個設定都在 `.agentintern/config.toml` 的 `[dispatch]` 區段：

```toml
[dispatch]
auto_risk = ["low"]   # 自動派工的風險等級；[] 代表關閉 auto-dispatch
wip_limit = 4         # 進行中的 issue 達到這個數量就停止派工
```

- `auto_risk`：`low`、`medium`、`high` 的子集合。只有風險在此集合內的例行 issue 會被標上 `agent-ready`。
- `wip_limit`：正整數。WIP 達到上限就不再派工。

**何時生效**：`ops.yml` 每兩小時在預設 branch 上執行 `agentintern auto-dispatch`，所以修改要 merge 進 `main` 之後的
第一次排程才會生效；留在 branch 或 PR 裡不會有任何效果。想在本機預覽，執行 `agentintern auto-dispatch --dry-run`。

## 把 agentintern 裝到別的 repo

步驟照順序做。每一步最後的「**確認**」是做完該看到的結果，看到了再往下。標「**（未實測）**」的步驟沒有真的跑過。
`init`、`audit`、`classify`、`labels sync`、`task pull`、`task done` 是在臨時 repo 上、用本機任務儲存代替 GitHub
試過的。三份 workflow 之後在 GitHub 上跑過（試跑 repo 裡的一個小 pnpm 專案、x86_64 runner）；不是下面每一步都照
本文做過，所以標記保留。本機任務儲存是在 `.agentintern/config.toml` 的 `[alm]` 設 `provider = "local"`，只供試跑：
正式安裝保持 `github`。

遇到困難當下就記：見[導入時遇到的困難](PILOT.md#導入時遇到的困難)。

需要 `git`、登入自己帳號的 `gh` CLI、Python 3.11 以上、Claude Code CLI（`claude`）、目標 repo 的 admin 權限；
沒有測試的 repo 另需要 Docker。

### 1. 取得 CLI 與範本

固定用 agentintern 的某一個 commit，CLI、範本、workflow 都用它：

```bash
SHA=$(gh api repos/LIAO-JIAN-PENG/agentintern/commits/main --jq .sha)
AI="$HOME/agentintern-src"
git clone https://github.com/LIAO-JIAN-PENG/agentintern "$AI"
git -C "$AI" checkout --detach "$SHA"
python3 -m venv "$AI/.venv"
"$AI/.venv/bin/pip" install "$AI"
export PATH="$AI/.venv/bin:$PATH"
```

**確認**：`agentintern --version` 印出版本，`echo $SHA` 印出 40 個字元。把這個 SHA 留下來。

### 2. 建私有副本，停掉會發版的 workflow（未實測）

裝在自己的 repo 時跳過這一步。要在別人的專案上試，用私有副本，不要 fork，才不會不小心寫到上游。

```bash
git clone https://github.com/OWNER/NAME NAME-trial
cd NAME-trial
gh repo create YOU/NAME-trial --private
git remote set-url origin https://github.com/YOU/NAME-trial.git
```

第一次 push 之前，刪掉會發版或部署、會關閉或鎖住 issue 的 workflow。跑 PR 測試的 CI 原樣保留。這一類的每個
workflow 都用 `git rm` 刪掉（`publish.yml` 只是例子）。用 HTTPS push workflow 檔案需要 `workflow` scope。只推
default branch：其他 branch 與 tag 還留著舊 workflow。

```bash
git rm .github/workflows/publish.yml
git commit -m "Remove publishing workflows from the trial copy"
gh auth refresh -h github.com -s workflow
git push -u origin HEAD
```

**確認**：`gh repo view YOU/NAME-trial --json visibility,isFork` 顯示 `PRIVATE` 與 `false`，
`gh workflow list -R YOU/NAME-trial` 只列出你留下的 workflow。

### 3. 安裝 Claude GitHub App（未實測）

開 <https://github.com/apps/claude>，只安裝在目標 repo。

**確認**：repo 的 Settings → GitHub Apps 列出 Claude。

### 4. 放模型 token（未實測）

第一個指令做一個這次試跑專用的 token；在第二個指令的提示出現時貼上，不要放在指令列。

```bash
claude setup-token
gh secret set CLAUDE_CODE_OAUTH_TOKEN -R YOU/NAME-trial
```

**確認**：`gh secret list -R YOU/NAME-trial` 顯示 `CLAUDE_CODE_OAUTH_TOKEN`。

**有什麼風險**。安裝依賴是在不帶 secret 的容器裡跑。專案的測試與 script 不是：agent 在帶著模型 token 和能寫這個
repo 的 token 的 job 裡執行它們，驗證員在帶著模型 token 的 job 裡執行 PR 的程式。惡意的依賴可能拿走這些 token。
所以：用試跑專用的 token、結束後撤銷；不放任何 personal access token（`AGENTINTERN_BOT_TOKEN` 留空）；不熟的
程式用私有副本。

### 5. 初始化並描述專案

在目標 repo 的 checkout 裡：

```bash
agentintern init
```

**確認**：列出 `.agentintern/config.toml`、`CLAUDE.md`、`.worktreeinclude`、
`.github/ISSUE_TEMPLATE/agent-task.yml` 與 `.gitignore`（已經存在的檔案不會動，只有 `.gitignore` 會加幾行）。接著改：

- `CLAUDE.md`：架構；build、test、lint 指令（agent 照這份檔案跑）；default branch 不是 `main` 時寫清楚。不打算寫
  `scripts/dev-up.sh` 就刪掉那一行。`audit` 對沒填的範本也會讓知識類檢查通過，所以要自己讀一遍。
- `.agentintern/config.toml`：`[alm] repo = "YOU/NAME-trial"`，指令才不會寫到別的 repo；
  `agent_login = "claude[bot]"`；`[risk] high_paths` 填「改了一定要人看」的檔案，例如登入程式。預設值含常見的依賴
  lockfile，但不知道你的目錄結構。已經有 `config.toml` 的專案要自己把 lockfile 加進 `high_paths`，例如
  `"**/pnpm-lock.yaml"`。

### 6. 環境、測試與 CI

repo 要到 S2 以上，`classify` 才會把任務判為 routine、可以派工（高風險或需要整合測試的任務要 S3）。

- 一個指令就能準備好環境，例如安裝依賴的 `scripts/dev-up.sh`。
- 自動化測試。沒有測試的話，先看[沒有測試的 repo 怎麼開始](#沒有測試的-repo-怎麼開始)。
- 在 `pull_request` 上跑測試的 CI workflow，它的 `name:` 在 repo 裡不能和別的 workflow 重複。

把這些放在另一條 branch，只 commit 它們的檔案，開 PR 並 merge 之後再往下：後面的步驟要有一次 GitHub 上的 CI 執行。
用 HTTPS push workflow 檔案需要 `workflow` scope（第 2 步）。

**確認**：在全新的 clone 上，先跑那個指令、再跑測試指令，都通過；PR 上看得到 CI 的 job，且已 merge。不熟的專案，
安裝和測試要在容器裡跑：在自己的機器上跑，它的程式會和你的 `gh` 登入放在一起執行。容器怎麼建、什麼不能放進去，見
[沒有測試的 repo 怎麼開始](#沒有測試的-repo-怎麼開始)（未實測）。

### 7. permissions 與 hooks（未實測）

從 agentintern 自己的設定開始，兩個 hook 都在裡面。repo 已經有 `.claude/settings.json` 時，把兩份合併，不要直接蓋掉：

```bash
mkdir -p .claude
cp "$AI/.claude/settings.json" .claude/settings.json
```

`hooks` 原樣保留。`permissions.allow` 裡的 `pytest`、`ruff`、`pip` 換成專案的測試與 lint 指令，
`permissions.deny` 裡的 `main` 換成 default branch。hooks 自己的拒絕清單是 `.agentintern/config.toml` 的
`[policy] deny_bash`，預設只擋 force push。

**確認**：`agentintern` 在 `PATH` 上時，在 repo 裡開 `claude`，請它執行 `echo hooks-check-1530`，尾巴放當下的時間，
讓每次的字串都不同。之後 `grep hooks-check-1530 .agentintern/audit/actions.jsonl` 印得出一行，
`agentintern log verify` 通過。別的 session 也可能寫進同一個 log，所以只看行數不能證明什麼。沒有這一行代表 hooks
沒有跑。

### 8. labels

```bash
agentintern labels sync
```

**確認**：印出 `✔ 17 labels synced`，`gh label list -R YOU/NAME-trial` 看得到 `agent-ready`（GitHub 這一側未實測）。

### 9. 三個 workflow（未實測）

下面會複製 `agent.yml`、`verifier.yml`、`report-gate.yml`：

```bash
mkdir -p .github/workflows
cp "$AI"/templates/workflows/*.yml .github/workflows/
```

repo 裡已經有同名檔案，或已經有 `name:` 是 `agent`、`verifier`、`report-gate` 的 workflow 時，先改掉其中一邊的
名字（驗證員等的是 `report-gate` 這個名稱）。每份範本開頭都寫了它要填的值。

| 要填的值 | 在哪幾份 | 怎麼決定 |
|---|---|---|
| `__FILL_AGENTINTERN_SHA__` | 三份都有 | 第 1 步的 SHA |
| `__FILL_CI_WORKFLOW__` | verifier | 第 6 步那個 CI workflow 的 `name:` |
| `__FILL_TEST_JOB__` | verifier | 裡面跑測試的 job，照 GitHub 顯示的名稱（matrix 的其中一格像 `test (24)`）：`gh run view RUN_ID --json jobs --jq '.jobs[].name'` |
| `__FILL_SETUP_ACTION__` | agent、verifier | CI 用來準備 runtime 的 action，例如 `actions/setup-node@v4` |
| `__FILL_SETUP_WITH__` | agent、verifier | 它的輸入，例如 `{ node-version: "24" }`，要寫死：`node-version-file` 與 `cache` 在這裡不能用 |
| `__FILL_INSTALL_IMAGE__` | agent、verifier | 有相同 runtime 的 container image，例如 `node:24` |
| `__FILL_INSTALL_COMMAND__` | agent、verifier | 見下面 |

安裝指令不能改到有追蹤的檔案，也不能留下沒被 ignore 的新檔案，否則那次執行會停下來。所以 `node_modules/` 要寫在
`.gitignore` 裡。

| 專案有 | 安裝指令 |
|---|---|
| `package-lock.json` | `npm ci --ignore-scripts` |
| `pnpm-lock.yaml` | `corepack pnpm install --frozen-lockfile --ignore-scripts --store-dir /tmp/pnpm-store`，再加下面兩處 |
| 沒有 lockfile | `npm install --ignore-scripts --no-package-lock`（不加這個旗標會寫出 lockfile） |

在容器裡建的 Python `.venv` 拿到 runner 上不能用，所以有依賴的 Python 專案目前不適用這幾份範本。

用 pnpm 時要多加一步：`agent.yml` 加在「Set up the project's runtime」之後，`verifier.yml` 加在 checkout PR 之前。
action 固定在撰寫本文時 `v4` tag 指向的 commit。`version` 要和 `package.json` 的 `packageManager` 欄位 `pnpm@` 後面
的字串完全相同：依它的原始碼，兩者不同時會停下來（未確認，沒跑過）。沒有 `packageManager` 欄位時，填專案使用的
pnpm 版本，安裝指令也寫同一個版本：`corepack pnpm@X.Y.Z install …`；否則 Corepack 會自己挑版本（在 `node:24` 裡
看到的）。

```yaml
      - uses: pnpm/action-setup@b906affcce14559ad1aafd4ab0e942779e9f58b1 # v4
        if: steps.classify.outputs.routine == 'true'   # verifier.yml 用 steps.pr.outputs.number
        with: { version: "X.Y.Z" }
```

另一處是在 `agent.yml` 的 `run` job 的 `env` 加 `pnpm_config_store_dir: /tmp/pnpm-store`，讓整個執行用同一個 pnpm
store。沒加時，安裝之後的 `pnpm add` 停在 `ERR_PNPM_UNEXPECTED_STORE`，先跑 `pnpm install` 也一樣。

store 要放在 repo 外面，所以表格的安裝指令帶 `--store-dir`：沒加時，`agent.yml` 和 `verifier.yml` 的安裝步驟都停在

```text
The install changed files that are not ignored:
?? .pnpm-store/
```

兩個錯誤是用 pnpm 11.1.1、`node:24`、arm64 的 Docker Desktop 看到的，`pnpm add` 是用第二個容器代替 runner。在
GitHub 的 x86_64 runner 上，兩個 workflow 的安裝步驟帶著這兩處設定跑過。沒試過的：agent 在那裡執行 `pnpm add`（所以
它的指令看不看得到這個變數也還不知道），以及其他 pnpm 版本（可能不認這個變數名稱）。

**確認**：`grep -v '^ *#' .github/workflows/{agent,verifier,report-gate}.yml | grep __FILL_` 沒有任何輸出。

### 10. 告訴驗證員怎麼跑測試（未實測）

寫 `.agentintern/verifier-environment.md`：一小段英文，用來取代驗證員指示裡描述 agentintern 自己環境的那段。
default branch 上沒有這個檔案時，驗證員會停下來。寫明在 `repo/` 用哪個指令跑測試、什麼已經裝好、哪些失敗是環境
造成而不是改動造成的。例如：

```markdown
Run the tests from repo/ with `npm test`; the dependencies are already in repo/node_modules. No database is running, so
a test that needs one fails here; that is not a defect of the PR.
```

**確認**：在裝好依賴的全新 clone 根目錄跑那段寫的測試指令，結果和那段寫的一致。還沒有測試時，它會失敗。不熟的
專案同第 6 步，在容器裡跑。

### 11. commit 到 default branch

三個 workflow 逐行看過，把第 5 到 10 步還沒 merge 的東西 commit，push 到 default branch。

**確認**：`agentintern audit --min-stage S2` 的 exit code 是 0，
`git show origin/HEAD:.agentintern/verifier-environment.md` 印出你寫的那段。

### 12. 把 `report-gate` 設成必過檢查（未實測）

沒設之前，`report-gate` 只是提示：沒有報告的 PR 一樣可以 merge。在 Settings → Branches（或 Rules）對 default branch
要求 `report-gate` 這個 status check；不是 `agent/` 開頭的 branch 會跳過這個 job，不會被擋。你的方案能不能在私有
repo 設必過檢查：未確認。

**確認**：從 `agent/` branch 開、沒有報告的 PR 無法 merge。

### 13. 派第一個任務（未實測）

用 *Agent task* 表單寫一張 issue（能自動檢查的驗收條件，加一行 `Type: bug | feature | docs | ci`）。別人的專案
要用自己的話改寫上游 issue，不要直接貼，免得把指示一起帶進來。

開 issue 之前想先試寫法，把內容存成檔案，執行 `agentintern classify --file task.md`，它不讀 GitHub。檔案是
Markdown：一行 `Type:`，接著是驗收條件，要的話再加打算改的路徑，各自在標題下用清單列出：

```markdown
Type: feature

## Acceptance criteria

- `npm test` passes

## Scope

- src/parse.js
```

`1` 是 issue 編號；`classify` 判為 routine 才加 label。

```bash
agentintern classify 1
gh issue edit 1 -R YOU/NAME-trial --add-label agent-ready
```

`classify` 判為 complex 時，看它列的原因改 issue 或 repo。

**確認**：`agent` 開始執行；它從 `agent/1-…` 開 PR；CI 與 `report-gate` 通過；驗證員留下意見；issue 上出現用量留言。
驗證員的意見只供參考：改動要自己看過，再 `agentintern review accept 1`，或
`agentintern review rework 1 --reason "…"`。

- `review rework` 會把 `agent-ready` 加回去，遠端 agent 自動再跑一次，再用一次模型額度。理由要寫 PR 編號（例如
  `PR #2`）：試過的那一次，agent 靠它找到原本的 PR；沒寫編號會怎樣沒試過。
- 驗證員對一個 commit 只審一次。要再審一次，刪掉它的 artifact `opinion-<commit SHA>`，再重跑任一個檢查。
- 只有留言的 job 失敗時，用 **Re-run failed jobs**：重跑全部 job 會發現 artifact 已存在而略過這個 commit。

### 14. 試跑結束（未實測）

在 Claude 帳號設定撤銷試跑 token（確切位置未確認），刪掉 secret
（`gh secret delete CLAUDE_CODE_OAUTH_TOKEN -R YOU/NAME-trial`，只刪 secret 不等於撤銷），移除 App。

**確認**：用舊 token 跑下面的呼叫會失敗。第一個指令單獨執行，貼上舊 token。

```bash
read -rs CLAUDE_CODE_OAUTH_TOKEN && export CLAUDE_CODE_OAUTH_TOKEN
```

```bash
claude -p hi
unset CLAUDE_CODE_OAUTH_TOKEN
```

## 沒有測試的 repo 怎麼開始

這種 repo 停在 S2 以下，`classify` 會把每個任務都判為複雜。門檻不要降：由人在場，帶著容器裡的 agent 補第一個測試。
`task pull`、commit、push、開 PR 由人在容器外做；容器裡不放個人的 `gh` 登入。**容器部分未實測。**`task pull`、
`task done`，以及在 `.git` 唯讀時讀 git 紀錄，是在相同路徑、沒有容器的情況下試過的。用 VM 也可以，規則相同；下面的
指令是容器版。

1. 做第 1 到 11 步，CI workflow 先自己寫好。測試指令要在沒有測試時失敗（`npm test`，不加 `--if-present`）。
   `task pull` 從 GitHub 上的 default branch 開分支，所以東西都要先推上去。在第一個測試 merge 之前，第 6 步那張 PR
   （照樣 merge）和 default branch 的 CI 會是紅的，第 11 步的 `audit` 檢查也不會過。

**確認**（GitHub 這一側未實測）：`gh workflow list -R YOU/NAME-trial` 列出你的 CI workflow、`agent`、`report-gate`、
`verifier`；第 6 步那張 PR 的 CI job 是失敗的；在 default branch 的全新 clone 上 `npm test` 失敗。

2. 為第一個測試寫一張 issue。驗收條件：全新 checkout 上測試指令通過；用 runtime 內建的 runner（`node:test`）、不加
   依賴；只改測試資料夾、`package.json` 的 test script 與環境 script；不改產品程式。專案一定要別的測試框架時，才另外
   允許改 `package.json` 的 `devDependencies` 與 lockfile。

**確認**：`agentintern classify 1`（`1` 是 issue 編號）判為複雜，並寫 `Required stage: S2; repo is at: S1`
（`language = "zh-TW"` 時是 `需要的階段：S2；repo 目前在：S1`）；Scope 有列 lockfile 時，需要的階段是 S3。這裡本來
就該如此：不要加 `agent-ready` label。

3. 建一個有專案 runtime、agentintern、Claude Code 和兩個 report skill 的 image。Node 專案把下面存成一個空資料夾裡的
   `Dockerfile`：

```dockerfile
FROM node:24
ARG AGENTINTERN_SHA
RUN apt-get update && apt-get install -y python3-venv
RUN git init -q /opt/src \
 && git -C /opt/src fetch -q --depth 1 https://github.com/LIAO-JIAN-PENG/agentintern "$AGENTINTERN_SHA" \
 && git -C /opt/src checkout -q FETCH_HEAD \
 && python3 -m venv /opt/agentintern && /opt/agentintern/bin/pip install -q /opt/src \
 && mkdir -p /opt/skills-plugin/skills \
 && cp -R /opt/src/plugin/.claude-plugin /opt/skills-plugin/ \
 && cp -R /opt/src/plugin/skills/verify-report /opt/src/plugin/skills/blocked-report /opt/skills-plugin/skills/
RUN npm install -g @anthropic-ai/claude-code
ENV PATH=/opt/agentintern/bin:$PATH
```

```bash
docker build --build-arg AGENTINTERN_SHA="$SHA" -t agentintern-task path/to/that/folder
```

**確認**（未實測）：build 沒有錯誤地結束，下面的指令印出兩個版本號，接著是 `blocked-report` 與 `verify-report`。

```bash
docker run --rm agentintern-task sh -c 'agentintern --version && claude --version && ls /opt/skills-plugin/skills'
```

4. `init` 寫出的 `.worktreeinclude` 列了 `.env` 與 `.env.local`，`task pull` 會把它列的檔案複製進 worktree，容器讀
   得到。把那兩行刪掉（或確認檔案裡沒有真的密鑰），並確認 `.gitignore` 有列這兩個檔案，`init` 不會加。接著在主
   checkout 接手任務。`--base` 是 default branch。

```bash
N=1
agentintern task pull $N --base master
REPO=$PWD
TASK="$REPO/.agentintern/tasks/$N"
```

**確認**：印出 `copied local files: none` 與 worktree 路徑，issue 上多了 `agent:human-takeover` label。印出的是檔名
時，先從 worktree 刪掉那個檔案再往下。

5. 啟動容器。只掛 worktree（可寫）和任務的 `history.md`（唯讀），不掛整個任務資料夾。worktree 的 `.git` 是一個
   檔案，用絕對路徑指向 `$REPO/.git/worktrees/…`，所以主 repo 的 `.git` 要掛在同一個路徑，否則讀不到 git 紀錄。
   兩者都掛唯讀：容器裡跑的東西不能改到你在外面跑的 `git` 會讀取或執行的內容。home 目錄裡的東西一律不掛。第一個
   指令單獨執行，貼上第 4 步的試跑 token，不要用你平常的登入；離開容器之後，第 7 步把它從你的 shell 清掉。

```bash
read -rs CLAUDE_CODE_OAUTH_TOKEN && export CLAUDE_CODE_OAUTH_TOKEN
```

```bash
docker run --rm -it --user "$(id -u):$(id -g)" -e HOME=/tmp \
  -e CLAUDE_CODE_OAUTH_TOKEN -e AGENTINTERN_REQUIRE_REPORT=1 -e AGENTINTERN_TASK=$N \
  -w "$TASK/worktree" \
  -v "$TASK/worktree:$TASK/worktree" \
  -v "$TASK/history.md:$TASK/history.md:ro" \
  -v "$REPO/.git:$REPO/.git:ro" \
  -v "$TASK/worktree/.git:$TASK/worktree/.git:ro" \
  -v "$TASK/worktree/.claude:$TASK/worktree/.claude:ro" \
  agentintern-task bash
```

容器裡的**確認**：`git log --oneline -1` 印得出 commit；
`touch "$(git rev-parse --git-common-dir)/probe" .git ../history.md` 三個都以 `Read-only file system` 失敗；找不到
`gh`。

6. 在容器裡執行 `claude --plugin-dir /opt/skills-plugin`，請它做 `../history.md` 裡的任務、照 verify-report skill、
   寫完 `.agentintern/out/verify.json` 就停：它不能 commit、push，也不能留言。告訴它 `change` 因此要從還沒 commit 的
   worktree 算，不是 skill 寫的 `<base>...HEAD` diff（在這裡是空的）：檔案看
   `git status --short --untracked-files=all`，行數看 `git diff --stat HEAD`，再加上每個新檔案的全部行數。全程看著。
   之後親手改壞兩三處行為，確認測試會失敗，再改回來。

容器裡的**確認**：`agentintern log verify` 回報大於 0 行，
`agentintern report validate .agentintern/out/verify.json` 通過。

7. 用 `exit` 離開容器，然後把試跑 token 從你的 shell 清掉：

```bash
unset CLAUDE_CODE_OAUTH_TOKEN
```

在容器外逐行看過 diff，不要在外面安裝或執行這個專案。`master` 一樣代表 default branch。`git status` 只能列出
   第 2 步允許的檔案。commit 與 push 時關掉 repo 的 git hooks，才不會有 hook 在容器外執行 worktree 裡的檔案。

```bash
W="$TASK/worktree"
REPORT="$W/.agentintern/out/verify.json"
git -C "$W" status
git -C "$W" add -A
git -C "$W" -c core.hooksPath=/dev/null commit -m "Add the first tests (#$N)"
git -C "$W" diff --shortstat origin/master...HEAD
git -C "$W" -c core.hooksPath=/dev/null push -u origin HEAD
{ echo "Closes #$N"; echo; echo '```json verify-report'; cat "$REPORT"; echo; echo '```'; } > "$TASK/pr-body.md"
```

`--shortstat` 那一行要和報告裡的 `change` 一致。讀一遍 `$TASK/pr-body.md`：接下來的指令會把它公開。

```bash
gh pr create -R YOU/NAME-trial --base master --head "$(git -C "$W" branch --show-current)" \
  --title "Add the first tests (#$N)" --body-file "$TASK/pr-body.md"
agentintern -C "$REPO" report post "$REPORT"
agentintern -C "$REPO" task done $N
```

**確認**（GitHub 這一側未實測）：PR 上 CI 與 `report-gate` 是綠的，並有驗證員的留言；`task done` 印出 handoff
檔案並移除 worktree。把你改壞過哪些行為寫在 PR 上。

merge 之後在主 checkout 跑 `git pull`，`agentintern audit --min-stage S2` 的 exit code 就是 0。接著做第 12 步。

<!-- translated-from: MAINTAINER.md sha256:2944920590846c55 -->
