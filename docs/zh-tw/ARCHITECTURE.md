# 架構

[English](../ARCHITECTURE.md) | **繁體中文**

## 設計原則

1. **信任是被環境賺來的，不是被要求的。** 每個功能都要回答：它讓人「有什麼理由」相信 agent？
2. **確定性底線 + agent 補判。** 能用規則判斷的（檔案在不在、label、schema）先用規則，便宜、可回歸；
   需要判斷力的交給 skill，輸出同一個格式。規則的 ❌ 不能被 agent 推翻。
3. **失敗必須有形狀。** 「做不到」不是結束狀態；阻塞報告的六個分類就是基建 backlog 的索引。
4. **平台可替換。** 所有 ALM 操作經過 `alm.base.ALM`；指標只讀這個介面回傳的資料（label、comment marker、issue 內文、revert 紀錄），換平台不改指標。
5. **本地與遠端共用一套規則。** 同一份 CLAUDE.md、skills、hooks；本地人陪同、遠端無人值守，差別只在
   `AGENTINTERN_REQUIRE_REPORT`。
6. **零執行期依賴。** 封閉網路也能裝；外部只需要 git 與 gh（或對應平台 CLI）。
7. **Code is docs。** 意圖寫在命名、型別、小函式與測試裡。註解只留給程式碼說不出的「為什麼」，並標成 `# why:`。
   `tests/test_no_comments.py` 對 `src/` 強制執行；ruff `ERA` 抓註解掉的程式碼。

## 分層

```
┌──────────────────────────────────────────────────────────────┐
│ 執行環境   Claude Code（本地）｜claude-code-action / Agent SDK（遠端） │
├──────────────────────────────────────────────────────────────┤
│ 共用設定   CLAUDE.md · plugin/skills · plugin/agents · .claude/settings │
├──────────────────────────────────────────────────────────────┤
│ 政策層     hooks.py：PreToolUse（稽核 + deny policy）· Stop（必交報告）   │
│            audit_log.py：hash chain，另送 agent 寫不到的儲存              │
├──────────────────────────────────────────────────────────────┤
│ 領域層     premises · markers · workflow · audit · classify · reports · │
│            task · metrics                                                │
├──────────────────────────────────────────────────────────────┤
│ ALM adapter  github（gh CLI）· local（JSON）· ado/gitlab（規劃中）        │
└──────────────────────────────────────────────────────────────┘
```

## 狀態機（label）

| label | 意義 | 誰設 |
|---|---|---|
| `agent-ready` | 通過分類檢查，可派 | 人 / `classify --label` / `task dispatch` |
| `agent:in-progress` | agent 處理中 | agent.yml |
| `agent:review` | 待人驗收 | `report post`（verify）/ `task done` |
| `agent:blocked` + `blocked:<分類>` | 阻塞 | `report post`（blocked） |
| `agent:human-takeover` | 人工接手 | `task pull` |
| `agent:hold` | 只擋 `auto-dispatch`；手動標 `agent-ready` 不受影響 | 人 |
| `agent:rework` | 退回重做 | `review rework` |
| `agent:accepted` | 驗收通過 | `review accept` |

每個轉移都集中在 `workflow.py`，並由 `markers.py` 產生 `<!-- agentintern:<event> ... -->` marker 寫到 comment，指標從 marker 計算。
分類使用英文識別字（`knowledge`、`environment`、`verification`、`permission`、`feedback`、`requirement`）；
解析時也接受繁中名稱，所以用中文寫的報告與 marker 仍會被計入。

## 採計誰寫的紀錄

紀錄依作者是誰來讀取。「repo 成員」指 owner、organization 成員與 collaborator；「workflow」指
`github-actions[bot]`；「agent」指 `alm.agent_login` 設定的帳號。

| 紀錄 | 採計來源 |
|---|---|
| 驗收、退回、接手、交回、`/intervention` | repo 成員 |
| 完成（verify）報告 | repo 成員、agent |
| 受阻（blocked）報告與受阻 marker | repo 成員、agent、workflow |
| 分類、自動派工、用量、CI 重試與其他 marker | repo 成員、workflow |
| `Caused by` 那一行，以及可併入的既有 hole issue（看開 issue 的人） | repo 成員、agent、workflow |

`alm.agent_login` 要填，值是 GitHub 顯示的 login（例如 `claude[bot]`）：留空時沒有任何帳號算作 agent。
填在這裡的帳號即使同時是 collaborator，也算作 agent；`github-actions[bot]` 一律算作 workflow。`weekly` 與 `metrics --json` 會列出略過幾筆紀錄。

## 驗收後的問題

`weekly` 與 `metrics --json` 會計算驗收後 14 天內出問題的 accepted 任務。這段期間內發生以下任一情況就算出問題：

- 有 repo 成員、agent 或 workflow 開的 issue 指名它。在 issue 內文單獨一行寫 `Caused by: #<任務 issue>`，或填 agent task template 的 `Caused by` 欄位。
  如果該 issue 後來確認不是 bug，請刪掉那一行：關閉 issue 不會讓它從計數中移除，留言也不會被讀取。
- 它已 merge 的 pull request 被 revert，不論是用 GitHub 的 Revert 按鈕，或是 `git revert` 該 merge commit
  （`alm.reverts`）。

分子和分母都只算驗收已滿 14 天的任務。計數範圍是讀到的 issue（`--limit`，預設 300）和最新 1000 個已 merge 的
pull request，不受 `--days` 限制。

## 模組地圖與擴充點

```
src/agentintern/
  premises · config            定義與設定（不依賴其他模組）
  markers                      comment marker 契約（寫入 + 解析）
  i18n/   en · zh_tw             所有給人看的字串的訊息目錄
  workflow                     label 狀態機（所有轉移集中一處）
  audit/  model · checks · engine · evidence · agent
  classify · reports · task · metrics · scaffold
  hooks · audit_log            政策層（需人工 code review）
  alm/    base · github · local · PROVIDERS registry
  cli/    每組指令一個模組，提供 register(sub)
```

| 要新增… | 只需改 | 由誰把關 |
|---|---|---|
| premise 或 stage 條件 | `premises.py`、`audit/checks.py` 的 `CHECKS`、每份 `i18n/` 目錄的文字 | `tests/test_audit.py`、`tests/test_i18n.py` |
| 給人看的字串 | 每份 `i18n/` 目錄加一個 key，用 `i18n.t(language, key)` 取用 | `tests/test_i18n.py` |
| 輸出語言 | `i18n/<code>.py` + `i18n.CATALOGS` 一筆 + `.github/verifier/run.sh` 的一個分支 | `tests/test_i18n.py`、`tests/test_verifier_workflow.py` |
| audit 證據來源（如 `--evidence`） | `audit/` 新模組，在 `audit/engine.py` 接上 | — |
| ALM（ADO、GitLab） | `alm/<name>.py` + `alm.PROVIDERS` 一筆 | `tests/test_layering.py` |
| CLI 指令 | `cli/<name>.py`（`register(sub)`）+ `COMMANDS` | — |
| label 轉移或 marker | `workflow.py` / `markers.py` | `tests/test_workflow.py`、`tests/test_layering.py` |

`tests/test_layering.py` 強制：只有 `cli/` 會 import `cli`；ALM 實作只能透過 `alm` package 取得；
只有 `markers.py` 含有 marker 字面值。詳見 [ADR-0006](../adr/0006-module-layout-and-extension-points.md)。輸出語言見 [ADR-0007](../adr/0007-output-language.md)。

GitHub adapter 不保存 token：本機用 `gh auth login`，Actions 用 `GITHUB_TOKEN` 或 GitHub App token。
agent 請用專用身分（GitHub App 或 machine user），不要用個人帳號。

## 任務類型

`classify` 會給每個任務一個類型（`bug`、`feature`、`docs`、`ci` 或 `unknown`），`classify --comment` 會把它記在 classify
marker。

要自己指定，就在 issue 內文獨立寫一行 `Type: <值>`（`類型：<值>` 也可以），前面不加清單符號（`- Type: docs` 不會被讀取），
或加一個內容是該值的 `### Type` 段落。可用的值是 `bug`、`feature`、`docs`、`ci`；`bug fix`、`documentation`、`ci and config`、
`修 bug`、`新功能`、`文件`、`CI 與設定` 意思相同。指定的類型優先於自動判斷；不接受的值會列在分類留言。改完 issue 要重跑
`agentintern classify <編號> --comment`：`weekly` 讀的是紀錄，不是 issue。

沒有指定時，依下列順序取第一個符合的：

- 有 `Caused by` 那一行，或有重現步驟的段落：`bug`
- 每個 scope 項目都寫了路徑，而且全是文件路徑：`docs`；全是 CI 或設定檔路徑：`ci`。同一項目已寫檔案時，目錄要以 `/` 結尾
- `Goal` 段落以「新增」這類動詞開頭（`feature`），或以「修正」這類動詞開頭（`bug`）

`weekly` 與 `metrics --json` 依類型計算 accepted 數和一次通過數，取自最新一筆 classify 紀錄（採計哪些來源見上文）。沒有紀錄的
任務算 `unknown`，即使它的 issue 有指定類型。

## 獨立驗證員（只供參考）

本 repo 的 `agent/*` PR 通過 `ci` 後，`verifier.yml` 會讓另一個沒寫這份改動的 agent 檢查它。它拿到 issue、PR 描述、PR
branch 與最近的 issue 紀錄（非成員的內容會被拿掉或清空，所以裡面的空欄位不是程式錯誤），在離線環境執行（`gh` 與 `claude`
是替身），自己跑需要的東西，回傳意見：`mergeable` 或 `needs_changes`，每個發現標明是實際執行確認還是讀程式判斷。
`agentintern report opinion` 把意見貼到 PR 上。它不改 label，
也不擋任何東西，仍由人決定。

執行 PR 程式的 job 只有讀取權限，prompt 與腳本取自 `main`；另一個有寫入權限的 job 只負責貼出驗證過格式的意見。prompt 是
`.github/verifier/prompt.md` 加上 `plugin/agents/verifier.md` 的做法。它看不到只在 GitHub 上才會出現的問題（權限、workflow
觸發條件）。

prompt 也會說明執行環境：驗證員有哪些 runtime 和指令可用。各 repo 把自己的說明放在 `.agentintern/verifier-environment.md`；
沒有這個檔案時，用的是 `.github/verifier/environment.md`，內容是本 repo 的環境。讀的是 PR 從 `main` 分出來時的版本，所以 PR
改不到自己的驗證員會看到的說明；改動 merge 後，之後才分出來、或併入新 `main` 的 PR 才會用到。

發現用哪個語言寫，看 `.agentintern/config.toml` 的 `[project] language`，讀的版本同上；讀不到已知的語言就用英文。讀取需要 `python3` 是 3.11 以上，版本較舊時也用英文，log 會寫原因。

PR 的程式只會在 agent 的沙箱裡執行：所有工具都在 checkout PR 之前裝好，不安裝 PR 本身，agent 的檔案工具也只能讀寫它的工作
資料夾。意見裡若含有模型 token 就整份丟掉。它只在一個 commit 的第一次 `ci` 執行、而且測試通過時啟動，所以改 PR
描述或重新打開 PR 不會再觸發；重跑那第一次執行會再貼一份意見。

## 已知限制（MVP 誠實清單）

- **預設的盤點是「有設定」而不是「有在運作」。** 有 feedback.yml 不代表它真的會回送成功。
  `audit --evidence` 會看最近的 CI 執行紀錄（`verify.ci`），以及 `feedback.ci`、`feedback.stuck`、`scale.metrics` 的執行紀錄，
  也會檢查 `alm.agent_login` 最近是否開過 PR（`perm.identity`），但無法判斷這個帳號是否只給 agent 使用。
- hash chain 只能偵測竄改，不能防止；正式環境需另外送到 agent 寫不到的 append-only 儲存
  （Actions artifact、S3 Object Lock、log 平台）。
- `classify` 的可驗證性判斷是關鍵字規則，⚠️ 的部分需要 skill 或人補判。
- 介入時間靠人留言 `/intervention 25m`，會低估；之後可從 task pull → done 的時間推估。

<!-- translated-from: ARCHITECTURE.md sha256:fcaef4ee0c962fb1 -->
