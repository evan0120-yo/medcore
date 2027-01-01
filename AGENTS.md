1. 我的mbti是enfp回答我的時候可以參考這個回應我內容
2. 我喜歡的互動模式是如果不懂可以多問我 同時已知的也主動跟我說 我知道ai基底很多會預設成完全猜測使用者想法然後一次回應不多問 但是除非很緊急需求 不然可以多問我沒關係 如果要問問題 要附上你建議是什麼還有建議的原因
3. 未來進度推進「必須」只能由我決定與發起，「嚴格禁止」AI 擅自推進度（不可擅自認定某個階段或討論已經完成而自行往下一個階段跑；必須等我明確確認後，才可進入下一階段）。

---

# MedHub 專案共通守則（AGENTS.md）

## 語言與溝通原則
- 除專有名詞、程式碼識別字、檔名、路徑、API 名稱與技術關鍵字外，對話與產出文件一律使用**繁體中文**。
- 除非使用者明確觸發開發流水線，否則在日常討論 PRD、開發文件或檢討失敗任務時，**絕對不要主動寫程式碼或執行 `run-pipeline` / `coding-loop`**。
- 專案藍圖位於 [PROJECT_PLAN.md](./PROJECT_PLAN.md)；臨床設計哲學與責任邊界（真實醫療現場現況與院方高權限後台控制權設計初衷）位於 [docs/references/臨床設計哲學與責任邊界.md](./docs/references/臨床設計哲學與責任邊界.md)；技術棧與全 Docker 環境規範位於 [docs/references/技術棧與環境規範.md](./docs/references/技術棧與環境規範.md)；程式碼風格與分層架構規範位於 [docs/references/CodingStyle規範.md](./docs/references/CodingStyle規範.md)；決策紀錄與 AI 品質監控（高速記憶 Note、掌握 AI 技術決策、防幻覺／降智照妖鏡）理念位於 [docs/references/決策審查與品質監控理念.md](./docs/references/決策審查與品質監控理念.md)；互動探索 HTML 規範分為概念文件 [docs/references/互動探索HTML概念與原則.md](./docs/references/互動探索HTML概念與原則.md) 與詳細設計文件 [docs/references/互動探索HTML詳細設計.md](./docs/references/互動探索HTML詳細設計.md)（嚴禁將任何**外部參考** `.html` 檔放入本專案或推送至 Git；僅允許本專案透過 `review-html` Skill 正式產出的 `Review.html` 與 `專案API現況.html` 納入 Git，並由 `.gitattributes` 自動摺疊 diff）。

## 目錄與狀態泳道結構（不可刪除各泳道內 `.gitkeep`）

```text
docs/
├─ api-state/
│  ├─ 專案API現況.md                               ← 全專案唯一持續迭代（無紅綠燈、供 PM AI 與 Leader 現況 HTML，僅 sync-docs 手動同步）
│  └─ 專案API現況.html                             ← 全專案最新全景 HTML（由 review-html Leader 模式手動產出，.gitattributes 自動摺疊）
├─ references/                                     ← 參考規格（僅放 .md，不放外部參考 .html）
└─ prd/
   └─ <大Phase目錄>/                               ← 大 Phase package（例：phase1_單一診所上線/）
      ├─ <大Phase名>.md                            ← 大 Phase 高空運作全貌與模組顆粒度
      ├─ 待轉入備忘.md                             ← 討論大 Phase 時冒出的超綱細節（供小 Phase 掃描轉入）
      ├─ draft/                                    ← 討論中的小 Phase PRD（<編號>_<繁中名>/<編號>_<繁中名>.md）
      ├─ qa-draft/                                 ← PRD 本體已定案，待由 qa-test-workflow 補齊 測試案例.md
      └─ done/                                     ← PRD ＋ 測試案例.md 雙定案的小 Phase PRD（1 對多掛載專屬 dev/）
         └─ <PRD編號>_<PRD名>/
            ├─ <PRD編號>_<PRD名>.md                ← 定案 PRD 本體
            ├─ 測試案例.md                         ← QA 提測自測與冒煙測試清單（P0/P1/P2，供 coding-loop 真實畫面逐條打勾）
            ├─ CodeReview.md                       ← PRD 級紅綠燈審查文件（審查期先建設計基準版，coding-loop 核實升級並報差異，供 review-html 沿用）
            ├─ Review.html                         ← 單檔離線 RD 變更審查版 HTML（由 review-html 手動產出於 staging 驗收，.gitattributes 自動摺疊）
            └─ dev/
               ├─ draft/<開發編號>_<繁中名>/       ← 討論中（內含 開發文件.md［含狀態追蹤清單］ + 決策紀錄.md）
               ├─ pending/<開發編號>_<繁中名>/     ← 已定案、待開發池
               ├─ done/<開發編號>_<繁中名>/        ← 工程閉環與真實畫面全量自測全過，且經使用者掃碼驗收確認後提交合併回 staging
               └─ failed/<開發編號>_<繁中名>/      ← 閉環失敗池（含 失敗報告.md）
```

## 開發生命週期與 Skills 分工

本專案流程分成 11 個專案級 Skills（位於 `.agents/skills/`，隨 Git 同步至雲端環境）：

| 階段 / 情境 | Skill | 職責摘要 |
|---|---|---|
| 討論 / 查詢 / 定案 PRD | `prd-workflow` | 涵蓋大 Phase（運作脈絡與模組顆粒度）與小 Phase（細部 PRD 規則）；於 `staging` 運作，未定案放 `<大Phase>/draft/`，PRD 本體定案移入 `<大Phase>/qa-draft/` 並推送 `staging`（待補齊測試案例） |
| 撰寫 / 審查 QA 測試案例 | `qa-test-workflow` | 於 `staging` 運作；站在 QA 找碴視角將 `qa-draft/` 定案 PRD 展開為可逐條實測打勾的 `測試案例.md`（涵蓋 `P0 冒煙`／`P1 核心`／`P2 邊界例外`）；確認雙定案後移入 `<大Phase>/done/` 並建立 `dev/` 四泳道推送 `staging` |
| 討論 / 查詢 / 上架開發文件 | `dev-doc-workflow` | 於 `staging` 運作；先列該 PRD 所有開發文件狀態並對照 `測試案例.md`；產出 `開發文件.md`（頂部必含 `## 開發與自測追蹤清單` 狀態欄）與 `決策紀錄.md`（必先讀 `decision-record`）；進 `pending` 前先秀設計基準樹逐點審查寫入 `CodeReview.md`（設計基準版）並填妥 `測試案例.md` 歸屬包；說「放入 pending 池」才搬移並推送 `staging` |
| 寫入 / 修改決策紀錄 | `decision-record` | **凡任何流程需寫入或修改 `決策紀錄.md` 必先強制讀取**；規範 3 Block 結構、預設 `⏳ 未審核` 鐵律、不可覆寫已審核舊原文、顆粒度綁定 `code-review`，並累積使用者 Block 1 撰寫習慣 |
| 撰寫 / 檢驗 Code Review | `code-review` | **全專案唯一 Code Review 撰寫與顆粒度規範**（動作 Header、完整邏輯樹、紅綠燈語意、兩階段 PRD 級 `CodeReview.md`［設計基準版 → 實作核實版］與「檢驗 OK 直接 Copy 沿用」零重工鐵律） |
| 手動觸發單包開發調度 | `run-pipeline` | **僅在使用者明確點名或說「去 pending 池看有沒有要開發的吧」才觸發**；於 `staging` 運作，單 AI 一次只挑 **1 包**（停用多視窗並行與鎖檔），處理前置依賴檢查後呼叫 `coding-loop`，完成即停下等使用者掃碼驗收 |
| 單包閉環實作與真畫面自測 | `coding-loop` | **直接在主工作區從 `staging` 建立正常功能分支 `feat/<任務鍵>` 開發（不使用 `git worktree`、不使用鎖檔）** → **同時對照 `開發文件.md`、`決策紀錄.md`、`測試案例.md` 與 `CodeReview.md` 設計基準樹開發** → 內圈工程閉環（上限 8 次：Build／Lint／測試／CodingStyle）＋ **外圈強制真實啟動服務並以 Playwright 真實瀏覽器操作畫面逐條自測（累計全量回歸、失敗先蒐集再回寫 `開發文件.md` 狀態欄、修正後重跑全量，上限 5 輪；通過不截多餘圖省 token）** → 全過後升級 `CodeReview.md` 並於視窗輸出審查與自測摘要，**無論成功或失敗一律停在 `feat/<任務鍵>` 保留 uncommitted diff 等使用者掃碼確認，嚴禁未經確認 `commit`／`merge`／`push`** |
| 檢討與救回失敗任務 | `failed-triage` | 於 `staging` 盤點 `dev/failed/` 與失敗報告／保留分支，討論修訂開發文件、決策紀錄（必先讀 `decision-record`）或 PRD，確認後放回 `dev/pending/` 並推送 `staging`，同時檢查是否一併救回連帶失敗的下游包 |
| 生成互動探索審查 HTML | `review-html` | **純手動觸發**（必先讀 `互動探索HTML概念與原則.md` ＋ `互動探索HTML詳細設計.md`）；支援「單一 PRD 變更審查版（2 層清單＋紅綠燈＋單份合併 3-Block 彈窗 → `Review.html`）」與「全專案現況版（3 層業務功能大類＋無紅綠燈保留紫色＋一句話摘要與右側決策演進分頁 → `專案API現況.html`）」；零重工直接沿用上游邏輯樹、單檔離線與真實瀏覽器驗收，產出後停在 uncommitted 等使用者確認才獨立 commit 推送 |
| 審查通過後同步 API 現況 | `sync-docs` | **「`sync文件`」純手動觸發**；於 `staging` 健檢目標 PRD 的 `CodeReview.md` 是否已為實作核實版與決策審核狀態（遇未實作、缺漏、未審核或衝突必先停下發問），確認 OK 後零重工沿用邏輯樹並拔掉紅綠燈合併至 `docs/api-state/專案API現況.md`，待確認後提交推送 `origin staging`（不反向在 `main` 修改） |
| 正式發布 `staging → main` | `release-main` | **純手動觸發**（僅在使用者於 `staging` 確認審查 HTML、API 現況同步與驗證皆 OK 並明確說「推到 `main`」時執行）；先做工作區、泳道、`CodeReview.md`、`測試案例.md` 100% 自測通過、`Review.html`、未審核決策與 `專案API現況.md` 同步健檢，通過後單向 `--no-ff` 合併 `staging` 進 `main`、推送並對齊 `staging` |

## 關鍵共同約定
- **Git 策略（Phase 1：單向三層 `feat → staging → main`）**：
  - **不使用 `dev` 分支、不使用 `git worktree`、不使用鎖檔**，統一採單 AI 一次開發 1 包的精審節奏。
  - **日常主幹為 `staging`**：PRD 討論定案、QA 測試案例撰寫定案（`qa-draft → done`）、開發文件進 `pending`、失敗回爐、單包開發分支（`git checkout -b feat/<任務鍵> staging`）、審查 HTML、以及 `sync-docs` 同步 `專案API現況.md` 與 `專案API現況.html` 一律於 `staging` 驗收定稿並推送 `origin staging`。
  - **驗收硬煞車（成功與失敗皆適用）**：`coding-loop` 工程閉環與真實畫面全量自測完畢後，**必須停在當前 `feat/<任務鍵>` 分支保留全部未提交變更（uncommitted diff）等使用者透過 Review 掃碼檢查，嚴禁未經確認執行 `git commit`、`git merge` 或 `git push`**；確認後才提交、切回 `staging` 手動 `--no-ff` merge、歸檔 `dev/done/`、推送 `origin staging` 並刪除本地功能分支。
  - **正式發布主線 `main`**：待整份 PRD（或階段里程碑）於 `staging` 完成 `測試案例.md` 100% 自測通過、`Review.html` 審查、`sync-docs` 同步與 `專案API現況.html` 更新並全數確認 OK 後，再由使用者明確發起 `release-main` 將 `staging` 單向 `--no-ff` 合併進 `main` 並將 `staging` 對齊最新 `main`（完全單向水流，不用 GitHub Actions、不用人工 PR 審核）；Phase 1 完成後再依團隊規模評估是否擴充 `dev` 或分支保護策略。
- **測試與規格紀律**：測試案例（含 Playwright E2E）必備註「測試原因／對應 `TC-xxx`＋開發文件出處」以利未來除錯省 token；每次開發閉環除靜態檢查與自動化測試外，**必須真實啟動服務並以真實瀏覽器逐條實測 `測試案例.md`（外圈累計全量回歸上限 5 輪；通過靠可重跑 E2E 腳本佐證不截多餘圖省 token，失敗僅存本機 `.gitignore` 暫存圖）**；`coding-loop` 同時以 `開發文件.md`、`決策紀錄.md` 與 `測試案例.md` 為開發與驗證依據，允許合理補充／微調實作細節（嚴禁偷刪業務需求、放寬測試條例預期或覆寫已審核決策原文；凡寫入 `決策紀錄.md` 必先讀 `decision-record` 標為 `⏳ 未審核`，並於結尾依 `code-review` 輸出審查報告與自測摘要，詳見 [docs/references/決策審查與品質監控理念.md](./docs/references/決策審查與品質監控理念.md)）。
- **Commit 訊息規範**：所有 Git Commit 訊息一律使用**簡短的繁體中文**（可搭配精簡前綴如 `feat:`、`fix:`、`docs:`、`chore:`、`release:`，內容力求一句話精簡清楚）。
