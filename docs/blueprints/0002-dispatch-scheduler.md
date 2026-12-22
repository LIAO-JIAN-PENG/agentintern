# 0002：把多核心排程的觀念導入派工

狀態：草稿｜去處（2026-12-22 核准，見 [0006](0006-verification-loop.md)）：縮成一條規則「等審查也算進上限」｜版本：建議 v0.4（v0.2 發版條件已定）

## 摘要

issue 是 task、agent 是 core、人的 review 是只能依序執行的部分。目標不是讓 agent 滿載，而是不要做出沒人審的 PR，並且先做該先做的。

## 證據（2026-12-16 較早的 session 查證，本稿未重查）

- 派工只看 label、milestone 與 issue 編號，沒有優先序與依賴。
- WIP 計數不含等 review 的任務，PR 堆著仍會派工。
- 沒有比對 issue 的 Scope；不過需要解衝突的 merge 只有 2 次。
- 等 review 共 174 小時，其中約 145 小時來自 3 次長等待，中位數約 7 分鐘：問題是整批沒人看。

## 方案（建議）

1. 等 review 的數量達上限就不派新工作。
2. 跳過 icebox、`agent:hold`（只代表等人）、以及被未完成 issue 擋住的工作。
3. 依 priority → milestone → 編號排序。priority 用行動定義：P0 停下手邊工作；P1 不做不能出貨；P2 可延後。
4. Scope 重疊只提醒，不擋派工。

## 不做什麼

- 把 Scope 當 lock：多數任務都改 `tests/`，會變成全部依序執行。
- 公平性：一直排不到的 P2 通常該關掉。
- 在 scheduler 會讀之前就新增 label。

## 怎樣算成功

- 等 review 達上限時沒有新派工。
- 被擋住的 issue 不會被派出。

## 待決定

1. 是否先手動用 priority 一兩週，再改自動派工。
2. 等 review 的上限是多少。
3. 依賴用 GitHub 的 blocked by 是否足夠。

## 審查紀錄

尚無。
