# ADR-0009: 本 repo 改用 zh-TW，code 維持英文

- Status: accepted
- Context: 專案目前由一人開發，維護者使用繁體中文。ADR-0005 要求一切以英文撰寫，docs 再附 zh-TW 版，
  拖慢開發速度，而現階段幾乎沒有需要讀英文內部文件的外部參與者。
- Decision:
  - issue、PR、comment、commit message、docs（含之後的 ADR）使用 zh-TW，專業術語保留英文。
  - code（identifier、檔名、branch 名稱、comment、`en` catalog）以及產品本身（`plugin/`、scaffold template、
    issue 與 PR template、`CLAUDE.md`）使用英文。
  - 英文只維護 `README.md` 作為對外的官方產品介紹，不需與 `README.zh-TW.md` 逐段同步。
  - 延續 ADR-0005 的 code is docs 規則。
- Consequences: 每次變更只需寫一份文件。`docs/` 既有的英文版不再更新，之後另行移除；ADR-0001–0008 保留英文原文。
  英文使用者只看得到產品介紹，有外部 contributor 時需重新檢視此決定。
