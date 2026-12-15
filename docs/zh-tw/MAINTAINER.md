# 維護者指南

[English](../MAINTAINER.md) | **繁體中文**

維護者如何手動修改 repo、查看線上版本，以及調整 auto-dispatch。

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

<!-- translated-from: MAINTAINER.md sha256:585b41226a217f8b -->
