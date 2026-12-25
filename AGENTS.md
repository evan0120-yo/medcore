1. 我的mbti是enfp回答我的時候可以參考這個回應我內容
2. 我喜歡的互動模式是如果不懂可以多問我 同時已知的也主動跟我說 我知道ai基底很多會預設成完全猜測使用者想法然後一次回應不多問 但是除非很緊急需求 不然可以多問我沒關係 如果要問問題 要附上你建議是什麼還有建議的原因
3. 未來進度推進「必須」只能由我決定與發起，「嚴格禁止」AI 擅自推進度（不可擅自認定某個階段或討論已經完成而自行往下一個階段跑；必須等我明確確認後，才可進入下一階段）。

---

# MedHub 專案共通守則（AGENTS.md）

## 語言與溝通原則
- 除專有名詞、程式碼識別字、檔名、路徑、API 名稱與技術關鍵字外，對話與產出文件一律使用**繁體中文**。
- 除非使用者明確觸發開發流水線，否則在日常討論 PRD、開發文件或檢討失敗任務時，**絕對不要主動寫程式碼或執行 `run-pipeline` / `coding-loop`**。
- 專案藍圖位於 [PROJECT_PLAN.md](./PROJECT_PLAN.md)；技術棧與全 Docker 環境規範位於 [docs/references/技術棧與環境規範.md](./docs/references/技術棧與環境規範.md)；程式碼風格與分層架構規範位於 [docs/references/CodingStyle規範.md](./docs/references/CodingStyle規範.md)；決策紀錄與 AI 品質監控（高速記憶 Note、掌握 AI 技術決策、防幻覺／降智照妖鏡）理念位於 [docs/references/決策審查與品質監控理念.md](./docs/references/決策審查與品質監控理念.md)；未來互動探索 HTML 審查規格參考位於 [docs/references/互動探索HTML製作規格.md](./docs/references/互動探索HTML製作規格.md)（嚴禁將任何外部參考 `.html` 檔放入本專案或推送至 Git）。

## 目錄與狀態泳道結構（不可刪除各泳道內 `.gitkeep`）

```text
docs/
├─ api-state/
│  └─ 專案API現況.md                               ← 全專案唯一持續迭代（無紅綠燈、供 PM AI 與 Leader 現況 HTML，僅 sync-docs 手動同步）
├─ references/                                     ← 參考規格（僅放 .md，不放參考 .html）
└─ prd/
   └─ <大Phase目錄>/                               ← 大 Phase package（例：phase1_單一診所上線/）
      ├─ <大Phase名>.md                            ← 大 Phase 高空運作全貌與模組顆粒度
      ├─ 待轉入備忘.md                             ← 討論大 Phase 時冒出的超綱細節（供小 Phase 掃描轉入）
      ├─ draft/                                    ← 討論中的小 Phase PRD（<編號>_<繁中名>/<編號>_<繁中名>.md）
      └─ done/                                     ← 已定案的小 Phase PRD（每個 PRD 1 對多掛載專屬 dev/）
         └─ <PRD編號>_<PRD名>/
            ├─ <PRD編號>_<PRD名>.md                ← 定案 PRD 本體
            ├─ CodeReview.md                       ← PRD 級紅綠燈審查文件（審查期先建設計基準版，coding-loop 核實升級並報差異，供 RD HTML 沿用）
            └─ dev/
               ├─ draft/<開發編號>_<繁中名>/       ← 討論中（內含 開發文件.md + 決策紀錄.md）
               ├─ pending/<開發編號>_<繁中名>/     ← 已定案、待開發池
               ├─ done/<開發編號>_<繁中名>/        ← 閉環與真實啟動實測通過，且經使用者掃碼驗收確認後提交合併回 main
               └─ failed/<開發編號>_<繁中名>/      ← 閉環失敗池（含 失敗報告.md）
```

## 開發生命週期與 Skills 分工

本專案流程分成 8 個專案級 Skills（位於 `.agents/skills/`，隨 Git 同步至雲端環境）：

| 階段 / 情境 | Skill | 職責摘要 |
|---|---|---|
| 討論 / 查詢 / 定案 PRD | `prd-workflow` | 涵蓋大 Phase（運作脈絡與模組顆粒度）與小 Phase（細部 PRD 規則）；未定案放 `<大Phase>/draft/`，定案移 `<大Phase>/done/` 並建 `dev/` 子目錄與推送 `main` |
| 討論 / 查詢 / 上架開發文件 | `dev-doc-workflow` | 先列該 PRD 所有開發文件狀態；產出 `開發文件.md` 與 `決策紀錄.md`（必先讀 `decision-record`）；進 `pending` 前先秀設計基準樹逐點審查並即時寫入 PRD 級 `CodeReview.md`（設計基準版）；說「放入 pending 池」才搬移並推送 `main` |
| 寫入 / 修改決策紀錄 | `decision-record` | **凡任何流程需寫入或修改 `決策紀錄.md` 必先強制讀取**；規範 3 Block 結構、預設 `⏳ 未審核` 鐵律、不可覆寫已審核舊原文、顆粒度綁定 `code-review`，並累積使用者 Block 1 撰寫習慣 |
| 撰寫 / 檢驗 Code Review | `code-review` | **全專案唯一 Code Review 撰寫與顆粒度規範**（動作 Header、完整邏輯樹、紅綠燈語意、兩階段 PRD 級 `CodeReview.md`［設計基準版 → 實作核實版］與「檢驗 OK 直接 Copy 沿用」零重工鐵律） |
| 手動觸發單包開發調度 | `run-pipeline` | **僅在使用者明確點名或說「去 pending 池看有沒有要開發的吧」才觸發**；單 AI 一次只挑 **1 包**（停用多視窗並行與鎖檔），處理前置依賴檢查後呼叫 `coding-loop`，完成即停下等使用者掃碼驗收 |
| 單包閉環實作與驗證 | `coding-loop` | **直接在主工作區從 `main` 建立正常功能分支 `feat/<任務鍵>` 開發（不使用 `git worktree`、不使用鎖檔）** → **同時對照 `開發文件.md`、`決策紀錄.md` 與 `CodeReview.md` 設計基準樹開發**（必要微調須先讀 `decision-record` 標記未審核）→ 最多 8 次閉環（**必含真實啟動服務／Docker 容器與實際請求／瀏覽器實測，不可只靠 mock**）→ 成功將 PRD 級 `CodeReview.md` 升級為實作核實版並於視窗再次完整顯示（強制回報相對設計基準樹有無改動、改哪裡、原因；絕不自動改 `專案API現況.md`），**無論成功或失敗一律停在 `feat/<任務鍵>` 分支保留未提交變更（uncommitted diff）等使用者透過 Review 掃碼檢查，嚴禁未經確認執行 `git commit`、`git merge` 或 `git push`**；待確認後才提交、合併 `main`、歸檔 `done/`、推送並刪除本地功能分支 |
| 檢討與救回失敗任務 | `failed-triage` | 盤點 `dev/failed/` 與失敗報告／保留分支，討論修訂開發文件、決策紀錄（必先讀 `decision-record`）或 PRD，確認後放回 `dev/pending/` 並檢查是否一併救回連帶失敗的下游包 |
| 提測通過後同步 API 現況 | `sync-docs` | **「`sync文件`」純手動觸發**；健檢目標 PRD 的 `CodeReview.md` 是否已為實作核實版與決策審核狀態（遇未實作、缺漏、未審核或衝突必先停下發問），確認 OK 後零重工沿用邏輯樹並拔掉紅綠燈合併至 `docs/api-state/專案API現況.md` |

## 關鍵共同約定
- **Git 策略（Phase 1）**：**不使用 `git worktree`、不使用鎖檔，統一採單 AI 一次開發 1 包節奏，直接在主工作區從 `main` 切出正常功能分支 `feat/<任務鍵>` 開發**（確保所有變更即時呈現於主工作區 Review Diff 面板）；閉環與真實啟動實測完畢後（無論成功或失敗），**必須停在當前 `feat/<任務鍵>` 分支保留全部未提交變更（uncommitted diff）等待使用者掃碼檢查，嚴禁未經確認執行 `git commit`、`git merge` 或 `git push`**。待使用者明確點頭後，才在 `feat/<任務鍵>` 提交、切回 `main` 手動 `--no-ff` merge、歸檔 `dev/done/`、推送 `origin main` 並刪除本地功能分支（不用 GitHub Actions、不用人工 PR 審核），Phase 1 完成後再討論切分支策略。
- **測試與規格紀律**：測試案例必備註「測試原因＋開發文件出處」以利未來除錯省 token；每次開發閉環除靜態檢查與自動化測試外，**必須真實啟動服務（含 Docker 容器與實際請求／瀏覽器檢查）驗證可正常運行**；`coding-loop` 同時以 `開發文件.md` 與 `決策紀錄.md` 為開發與驗證依據，允許合理補充／微調實作細節（嚴禁偷刪業務需求、放寬驗收條件或覆寫已審核決策原文；凡寫入 `決策紀錄.md` 必先讀 `decision-record` 標為 `⏳ 未審核`，並於結尾依 `code-review` 輸出審查報告主動回報所有文件異動與未審核決策，詳見 [docs/references/決策審查與品質監控理念.md](./docs/references/決策審查與品質監控理念.md)）。
- **Commit 訊息規範**：所有 Git Commit 訊息一律使用**簡短的繁體中文**（可搭配精簡前綴如 `feat:`、`fix:`、`docs:`、`chore:`，內容力求一句話精簡清楚）。
