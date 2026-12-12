# ADR-0005：預設英文、文件附繁中版、code is docs

[English](0005-english-default-code-is-docs.md) | **繁體中文**

- 狀態：已採用（v0.1）
- 背景：agentintern 定位為全球使用；維護者是台灣人，早期使用者有不少人讀繁體中文。
- 決定：
  - 所有內容預設英文：程式碼、識別字、CLI 訊息、報告欄位、commit、issue、PR。
  - 給人看的文件與使用說明另附繁中版 `<name>.zh-TW.md`，放在英文主版本旁邊；同一個變更裡一起更新，
    第一行互相連結。給 agent 看的檔案（CLAUDE.md、plugin skills/agents）與 seed issues 只有英文。
  - Code is docs：`src/` 不寫註解與 docstring；真正必要的「為什麼」標成 `# why:`。
    由 `tests/test_no_comments.py` 與 ruff `ERA` 強制。
- 影響：前提分類與風險等級從中文改為英文識別字。`Premise.parse` 仍接受繁中名稱，舊報告與
  `<!-- agentintern:blocked category=… -->` marker 照樣計入；GitHub 上既有的 `blocked:<中文分類>` label
  需要用 `agentintern labels sync` 重建。`classify` 仍會辨識 spec 裡的中文關鍵字，因為那是輸入資料而不是訊息。
