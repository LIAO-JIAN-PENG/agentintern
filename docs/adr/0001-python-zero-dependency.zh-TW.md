# ADR-0001：Python、零執行期依賴

[English](0001-python-zero-dependency.md) | **繁體中文**

- 狀態：已採用（v0.1）
- 背景：目標環境包含封閉網路；工具要能被 hook 頻繁呼叫（每次工具呼叫一次），啟動要快、安裝要簡單。
- 決定：Python 3.11+，只用標準函式庫（tomllib、argparse、json、subprocess）；外部只依賴 git 與平台 CLI（gh）。
- 取捨：放棄 pydantic/typer 的便利；schema 驗證自己寫（reports.py），範圍小可接受。
  若 hook 延遲成為問題，熱路徑（pre-tool-use）可改寫為 Go 單檔執行檔，介面不變。
