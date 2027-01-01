---
name: coding-loop
description: MedHub 單包閉環開發與驗證執行層（Worker）。由 run-pipeline 調度呼叫，或於使用者明確指名開發某一包 pending 開發文件時執行。負責直接在主工作區從 staging 建立正常功能分支 feat/<任務鍵>（嚴禁使用 git worktree 或鎖檔）、同時讀取開發文件與決策紀錄實作與補齊標註測試、最多 8 次閉環驗證（必含真實啟動服務／Docker 容器與實際請求／瀏覽器實測）、成功依 code-review 升級 PRD 級 CodeReview.md 並於視窗輸出紅綠燈階層審查。無論成功或失敗，開發結束一律停在 feat/<任務鍵> 分支保留未提交變更（uncommitted diff）等使用者透過 Review 按鈕掃碼確認，嚴禁未經確認執行 git commit、git merge 或 git push（確認後才提交、合併 staging、歸檔 done/、推送 origin staging 並刪除本地分支；絕不自動推 main、絕不自動觸發 review-html 或改動專案API現況.md）。日常討論絕對不要觸發。
---

# 單包閉環開發守則（coding-loop）

**語言規則：除程式碼識別字、路徑、API 名稱與技術關鍵字外，一律使用繁體中文撰寫回報與註解。**

## 黃金原則

1. **同時讀取 `開發文件.md` 與 `決策紀錄.md` 作為開發與驗證依據**：實作前必同時完整閱讀兩份文件（精準掌握規格與背後的設計意圖／禁忌邊界），閉環 Review 亦須同時核對兩者（設計理念詳見 `docs/references/決策審查與品質監控理念.md`）。
2. **直接使用正常功能分支開發（不用 `worktree`、不用鎖檔），且驗收前嚴禁 `commit`、`merge` 或 `push`**：
   - **禁止使用 `git worktree`**：統一採單 AI 一次開發 1 包的精審節奏，直接在主工作區從 `staging` 執行 `git checkout -b feat/<任務鍵> staging` 建立並切換功能分支，確保所有改動直接出現在主工作區，徹底避免 Review Diff 按鈕抓不到變更的問題。
   - **不使用鎖檔**：已停用 `docs/locks/` 鎖檔機制，驗收前徹底零觸碰 `origin/staging` 與 `origin/main`。
   - **驗收硬煞車（無論成功或失敗皆嚴格遵守）**：閉環與真實啟動實測完畢後，**嚴禁未經使用者確認即執行 `git add`、`git commit`、`git merge` 或 `git push`**！所有檔案修改一律保留在當前 `feat/<任務鍵>` 分支的 **uncommitted diff 狀態**，等使用者直接點開 Review 按鈕掃碼檢查；待使用者明確點頭確認後，才執行提交、合併回 `staging`、歸檔 `dev/done/`、推送 `origin staging` 並刪除本地功能分支（`staging → main` 則由使用者後續確認審查 HTML 後另行手動觸發 `release-main`）。
3. **一次全寫完再進閉環**：先依照 `開發文件.md` 與 `決策紀錄.md` 把全部功能與測試實作完畢，再進入閉環驗證；開發過程因除錯需要可小跑局部指令，但**不要寫一點就跑整套全量驗證**。
4. **強制真實啟動實測（不可只靠靜態檢查與 Mock）**：
   - 每包開發閉環**必須實際啟動可運作的服務**（若有 Docker 環境，必跑根目錄 `compose.yml` 及／或 `deploy/docker-compose.test.yml` 實際建置與啟動容器；若為純本機環境，必實起後端與前端服務），實際打通關鍵 API 並用瀏覽器驗證前端畫面渲染、互動與無 console 報錯，測完後務必停止並清理測試容器與資料卷。
5. **開發期文件微調彈性與防失控紅線**：實作過程中若發現 `開發文件.md` 漏寫實作細節或因框架／套件限制須合理微調技術方案，**允許同步補充／修訂 `開發文件.md` 與 `決策紀錄.md`**（維持推進彈性），但必須嚴守三條紅線：
   - **寫入決策必讀 Skill**：凡要修改或新增任何 `決策紀錄.md` 內容，**必須先強制讀取 `.agents/skills/decision-record/SKILL.md`**，所有新增或實質調整條目一律標為 `⏳ 未審核`，且絕不覆寫既有 `✅ 已審核` 條目原文（須保留原文標記 `擬由 D-xx 取代` 再新增條目）。
   - **禁止偷降驗收標準**：嚴禁為了讓測試過關而擅自刪減業務需求、放寬驗收條件或跳過回歸測試；若確認為業務需求／規格本身有無法以微調化解的根本矛盾，仍應直接中止並寫進 `失敗報告.md` 走失敗收尾（步驟 4C）。
   - **異動與未審核必須主動回報**：開發全部 OK 後，必須重新檢查 `決策紀錄.md`，並於步驟 5 Code Review 最顯眼處主動交代「本次是否修改 `開發文件.md`／`決策紀錄.md`」及「所有 `⏳ 未審核` 決策清單」，絕不可默默修改卻不報告。

---

## 執行步驟

### 1. 在主工作區從 `staging` 建立正常功能分支 `feat/<任務鍵>`（不用 `worktree`、不用鎖檔）
任務鍵格式為 `<PRD編號>_<開發編號>`（例如 `02_01`）。

1. 確認主工作區目前工作區乾淨（`git status` 無未提交變更）；若主工作區已有未提交變更，**立刻停下提醒使用者處理**，絕不擅自 `reset` 或丟棄。
2. 切至 `staging` 並執行 `git pull origin staging`（只同步最新進度，**不 push**）。
3. 確認目標任務位於 `dev/pending/`。
4. 直接建立並切換至功能分支：
   - 指令：`git checkout -b feat/<任務鍵> staging`
   - 若同名分支 `feat/<任務鍵>` 已殘留，先停下確認原因，不任意覆蓋歷史分支。

### 2. 全量實作與補齊標註測試
在主工作區的 `feat/<任務鍵>` 分支內：
1. 完整閱讀以下必讀檔案：
   - 目標任務的 `開發文件.md` 與 `決策紀錄.md`（兩份皆為開發與驗證依據）
   - 所屬 PRD 根目錄的 `CodeReview.md`（設計審查期建立之 **`📝 設計基準版`** 邏輯樹，作為實作路線與差異比對基準）
   - `docs/references/技術棧與環境規範.md`
   - `docs/references/CodingStyle規範.md`
   - `docs/references/決策審查與品質監控理念.md`
   - `.agents/skills/code-review/SKILL.md`（唯一 Code Review 顆粒度與 PRD 級 `CodeReview.md` 規範）
   - 相關現有程式碼
   - *(若實作過程中需要修改或新增 `決策紀錄.md`，**必須先強制讀取 `.agents/skills/decision-record/SKILL.md`**)*
2. 一次把 `開發文件.md`、`決策紀錄.md` 與 `CodeReview.md` 設計基準樹內所有功能與測試全部實作完成（功能與測試一起寫，不拘先後順序），並嚴格遵守 `CodingStyle規範.md`（包含四層架構 `Controller → UseCase → Service → Repository`、讀寫分離 `commands/queries`、跨 Boundary 呼叫鐵律、`UseCase` 以 `# 1. 2. 3.` 1:1 對齊開發文件流程圖且保持簡潔、`enums` 使用等）。
3. **測試檔案目的與註解硬規則**：
   - 測試的目的不是走形式 TDD，而是讓專案變複雜後、未來改 A 壞 B 時能讓 AI **快速定位問題並大幅省 token**。
   - **每個測試案例（test case）上方都必須寫清楚兩件事**：
     1. **測試原因／保護點**：這條測試在防什麼回歸？為什麼不能壞？
     2. **開發文件出處**：精確標明對應的開發文件路徑與章節（例：`出處：docs/prd/phase1_單一診所上線/done/01_xxx/dev/done/01_yyy/開發文件.md §4.2`）。

### 3. 閉環驗證 Loop（上限 8 次，必含真實啟動實測）
確認 `開發文件.md`、`決策紀錄.md` 與 `CodeReview.md` 設計基準樹對應內容皆已寫完後，在主工作區 `feat/<任務鍵>` 分支正式開始閉環驗證：

```text
loop_count = 1 .. 8
├─ 檢查 1：全專案 Build／Lint／Format／Typecheck／契約同步通過（如 make check）
├─ 檢查 2：全專案自動化測試通過（不可跳過）
├─ 檢查 3：真實啟動服務與端到端實測通過（不可只靠 mock！）
│           ├─ 實際啟動開發／提測服務（優先以 compose.yml 與 deploy/docker-compose.test.yml 真實建置啟動容器）
│           ├─ 實打本次新增／異動的真實 API 端點（驗證 DB Migration、真實狀態碼、回傳格式與副作用）
│           ├─ 實際用瀏覽器開啟前端畫面驗證渲染、樣式、主要互動與多語系切換正常、無嚴重 console 錯誤
│           └─ 實測完畢務必停止服務並清理容器與測試資料卷（docker compose down -v）
└─ 檢查 4：依開發文件、決策紀錄、設計基準樹與 CodingStyle規範 自行 Code Review
            ├─ 逐條對照 開發文件.md、決策紀錄.md（現行條目）與 CodeReview.md 設計基準樹確認無漏做、無偏離設計意圖、無隱藏 bug
            ├─ 確認所有將呈現於 Code Review 的 🟢 新增 / 🟡 修改 / 🔴 移除 節點皆有對應決策或需求依據；若實作期相對設計基準樹有任何改動或補充，確認已依 decision-record Skill 同步更新並標記 ⏳ 未審核（且未偷覆寫既有已審核原文）
            ├─ 逐條對照 docs/references/CodingStyle規範.md 確認四層結構、讀寫分離、跨 Boundary 鐵律、UseCase 1.2.3 步驟對應流程圖且簡潔
            └─ 確認每個新增測試案例都已標註「測試原因 + 開發文件出處」
       │
       ├─ 四項全數通過 ──> 立刻跳出 Loop → 審查本包 決策紀錄.md 與設計基準樹差異 → 走【步驟 4A：待驗收收尾】
       ├─ 確認為業務需求／規格根本矛盾（不可靠合理微調細節化解） ──> 嚴禁偷降驗收標準 → 立刻停下 → 走【步驟 4C：失敗收尾】
       └─ 有實作、測試或文件細節需合理微調：
           ├─ loop_count < 8 → 修正問題（若改動決策紀錄須先讀 decision-record Skill 標為 ⏳ 未審核），loop_count + 1，重跑完整四項檢查
           └─ loop_count == 8 仍未過 → 停下 → 走【步驟 4C：失敗收尾】
```

### 4A. 待驗收收尾（核實更新 PRD 級 `CodeReview.md`，嚴禁 `commit` / `merge` / `push`）
1. **核實並更新 PRD 級 `CodeReview.md`（必先強制讀取 `.agents/skills/code-review/SKILL.md`）**：
   - 在當前分支重新檢查本包 `決策紀錄.md` 與實際完成的程式碼，並比對設計審查期已寫入的 **`CodeReview.md` 設計基準樹**（`docs/prd/<大Phase目錄>/done/<PRD編號>_<PRD名>/CodeReview.md`）：
     - 若完全符合設計基準樹：零重工直接沿用既有中文邏輯樹，補齊真實檔案路徑與閉環驗證摘要（含真實啟動實測結果），將本包涵蓋範圍之狀態翻為 **`✅ 實作核實版`**，並於 `## 0.` 明確記載「相對設計基準樹：無改動」。
     - 若實作期有改動設計基準樹：同步更新對應節點為真實實作結果，**並於 `## 0.` 逐條詳列「改動了哪個節點、原設計是什麼 → 改成了什麼、為什麼改、對應之 `⏳ 未審核` 決策編號」**。
   - **嚴禁自動改動 `docs/api-state/專案API現況.md`**，亦**嚴禁自動觸發 `review-html` 或 `release-main`**。
2. **驗收硬煞車（嚴禁 `commit`、`merge`、`push`）**：
   - **絕對禁止**執行 `git commit`、`git merge` 或 `git push`！
   - 將本次所有程式碼、測試、契約快照與 PRD 級 `CodeReview.md` 全數保留在主工作區 `feat/<任務鍵>` 分支的 **uncommitted diff 狀態**，讓使用者可以直接點開 Review 按鈕檢視完整程式碼差異。
   - 依下方【步驟 5】於對話視窗完整輸出紅綠燈階層 Code Review、設計基準樹差異報告與真實啟動實測證據，明確告知使用者：**目前程式碼停在主工作區分支 `feat/<任務鍵>`（未 commit、未 merge、未 push），請先透過 Review 掃碼檢視，確認沒問題再指示提交合併回 `staging`**。

### 4B. 使用者驗收確認後之提交、合併回 `staging` 與歸檔（僅於使用者明確點頭後執行）
- **若使用者掃碼發現問題／怪 code**：直接在當前 `feat/<任務鍵>` 分支修正（同樣先不 `commit`），重跑完整閉環驗證（含真實啟動實測）並更新 `CodeReview.md`，再次停在 uncommitted diff 回報等使用者確認。
- **僅在使用者明確確認「OK，合併推 staging」（或明確確認合併）後**，執行正式收尾：
  1. 於當前 `feat/<任務鍵>` 分支提交本次所有開發成果：
     - `git add -A`
     - `git commit -m "feat(<任務鍵>): <簡短繁中摘要>"`
  2. 切回 `staging` 並拉取最新：
     - `git checkout staging`
     - `git pull origin staging`
  3. 手動合併分支（不使用 GitHub Actions / PR）：
     - `git merge --no-ff feat/<任務鍵> -m "feat(<任務鍵>): <任務名稱>"`
     - 若與遠端新 commit 發生衝突（含同一 PRD 的 `CodeReview.md`）：解決衝突並保留雙方完整內容後，**必須重新執行一次全專案 Build 與測試確認全過**，再完成 merge commit。
  4. 歸檔開發任務包：
     - `git mv <dev/pending/任務資料夾> <dev/done/任務資料夾>`
     - `git add -A`
     - `git commit -m "chore(pipeline): 完成 <任務鍵> 並歸檔"`
  5. 推送至遠端 `staging`（**絕不自動推 `main`**）：
     - `git push origin staging`
     - 若 push 因遠端更新而被拒：執行 `git pull --no-rebase origin staging`（若有程式碼變動重跑一次 Build + 測試確認綠燈）再 `git push origin staging`。
  6. 刪除已合併的本地功能分支：
     - `git branch -d feat/<任務鍵>`
  7. 回報已合併推上 `origin/staging`；若所屬 PRD 的全部開發包皆已進 `dev/done/`，溫馨提醒使用者可依自身節奏在 `staging` 依序手動觸發 `review-html`（產出 `Review.html` 審查）→ `sync文件`（同步 `專案API現況.md`）→ 更新 `專案API現況.html` → 最後由 `release-main` 單向發布至 `main`。

### 4C. 失敗收尾（超過 8 次或規格矛盾，同樣嚴禁 `commit` / `push`）
1. 在目標任務包內撰寫 `失敗報告.md`，清楚記錄：
   - 失敗類型（`超過 8 次閉環上限` 或 `開發文件規格矛盾`）
   - 當前分支名稱（`feat/<任務鍵>`）
   - 各次 Loop 卡關摘要、實際錯誤訊息與根因分析
   - 若為規格矛盾，精確列出 `開發文件.md` 的矛盾章節與建議修正方向
2. **嚴禁執行 `git commit`、`git merge` 或 `git push`**：
   - 將所有修改過的程式碼與 `失敗報告.md` 原封不動留在主工作區 `feat/<任務鍵>` 分支的 **uncommitted diff 狀態**，讓使用者可直接點開 Review 按鈕檢視失敗現場。
3. 直接向使用者回報失敗摘要與 `失敗報告.md` 內容，由使用者決定：直接在當前分支修訂重跑，或確認後先 commit 保留失敗分支、再切回 `staging` 將任務包移入 `dev/failed/`。

---

### 5. 成功待驗收必出格式：紅綠燈階層 Code Review 與基準樹差異回報（對話視窗再次顯示）

每次完成一包閉環與真實啟動實測後，**必須嚴格遵循 `.agents/skills/code-review/SKILL.md` 的唯一格式與顆粒度規範**，於對話視窗**再次完整顯示**本次任務包的實作核實版 Code Review（與步驟 4A 已落檔更新之 PRD 級 `CodeReview.md` 完全一致）：

- **`0. 設計基準樹差異與文件／決策體檢`**（最高優先顯示，照妖鏡核心）：
  - **相對設計審查期 `CodeReview.md` 設計基準樹有無改動**：明確回答 `無改動（100% 依原定設計基準樹實作）` 或 `有改動`（若有改動，**必須逐條列出：改動節點、原本是什麼 → 改成什麼、原因是什麼**）。
  - **文件異動宣告**：明確宣告本次是否異動 `開發文件.md`／`決策紀錄.md`。
  - **未審核決策清單**：列出本包所有仍為 `⏳ 未審核` 的決策條目（若無亦明確註記）。
- **`1. 總覽與業務分類清單`**（本次涵蓋之 API／主流程與紅綠燈）
- **`2. 紅綠燈圖例`**
- **`3. 各 API／主流程完整階層邏輯樹`**（必含操作位置、真實入口／route、中文動作 Header `取值：`／`驗證：`／`取值驗證：`、`[共用: 方法名]` 展開、以及每個增刪改節點對應的 `[D-xx]`／`[PRD]` 依據）
- **`4. Schema 變更樹`**（有改表才列，同樣套紅綠燈與依據）
- **`5. 閉環驗證與真實啟動實測摘要`**（Loop 次數、實跑 Build／Test 指令與結果、**真實啟動服務／Docker 容器與實打端點／瀏覽器畫面驗證結果**、新增測試檔案清單、PRD 級 `CodeReview.md` 落檔路徑），最後**明確提示**：
  - 本包目前停在主工作區分支 `feat/<任務鍵>`，**尚未 `commit`、尚未 `merge`、尚未 `push` 至 `staging`**，請先透過 Review 按鈕掃碼檢視完整 diff，確認沒問題再指示提交合併至 `staging`；
  - 待整份 PRD 於 `staging` 全數完成後，可依序於 `staging` 手動觸發 `review-html`（`Review.html` 審查）→ `sync文件`（同步 `docs/api-state/專案API現況.md`）→ 更新 `專案API現況.html`，全部確認 OK 再由 `release-main` 單向發布至 `main`。
