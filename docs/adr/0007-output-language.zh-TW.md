# ADR-0007：可設定的輸出語言，機器契約維持英文

[English](0007-output-language.md) | **繁體中文**

- 狀態：已採用（v0.1）
- 背景：用其他語言 review agent 工作的團隊，必須讀全英文的報告、盤點與留言。輸出有兩個來源：程式產生的文字，以及
  agent 自己寫的內容；其中一部分會被機器解析（metrics、CI report gate）。
- 決定：
  - 程式產生的文字來自 `i18n/` 的訊息目錄（`en`、`zh-TW`），依生效的語言選用：
    `--language` > `AGENTINTERN_LANGUAGE` > `[project] language` > `en`。缺少的 key 會退回 `en`；
    由 test 確保各目錄的 key 與 placeholder 完全一致。
  - agent 撰寫的內容遵循同一個設定：每個 skill 和 agent 都要求先執行 `agentintern language`，再用該語言撰寫給人看的文字；
    `audit --agent` 會把語言寫進 prompt。
  - 機器契約不隨語言改變：marker、JSON key、列舉值、label、branch 名稱。驗收條件一律照原文引用。
  - 終端機上的 CLI 狀態訊息與錯誤訊息暫時維持英文。
- 影響：一個設定就能切換整個 repo，本機與遠端 agent 都適用，不影響 metrics 和 gate。
  新增一種語言 = 一個目錄模組 + `i18n.CATALOGS` 一筆登記。
