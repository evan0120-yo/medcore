---
name: coding-loop
description: MedHub 單包閉環開發與驗證執行層（Worker）。由 run-pipeline 調度呼叫，或於使用者明確指名開發某一包 pending 開發文件時執行。負責非同步搶鎖、建立 git worktree、同時讀取開發文件與決策紀錄實作與補齊標註測試、最多 8 次閉環驗證、成功依 code-review 增量更新 PRD 級 CodeReview.md 並手動 merge 回 main、同時於視窗輸出紅綠燈階層審查（含文件異動與未審核決策回報，絕不自動改動專案API現況.md），失敗保留分支並移入 failed 池。日常討論絕對不要觸發。
---

# 單包閉環開發守則（coding-loop）

**語言規則：除程式碼識別字、路徑、API 名稱與技術關鍵字外，一律使用繁體中文撰寫回報與註解。**

## 黃金原則

1. **同時讀取 `開發文件.md` 與 `決策紀錄.md` 作為開發與驗證依據**：實作前必同時完整閱讀兩份文件（精準掌握規格與背後的設計意圖／禁忌邊界），閉環 Review 亦須同時核對兩者（設計理念詳見 `docs/references/決策審查與品質監控理念.md`）。
2. **使用獨立 `git worktree`**，所有開發與測試都在 worktree 進行；成功後**手動下 git 指令 merge 回 `main`**（不用 GitHub Actions、不用等人工審核 PR）。
3. **一次全寫完再進閉環**：先依照 `開發文件.md` 與 `決策紀錄.md` 把全部功能與測試實作完畢，再進入閉環驗證；開發過程因除錯需要可小跑局部指令，但**不要寫一點就跑整套全量驗證**。
4. **開發期文件微調彈性與防失控紅線**：實作過程中若發現 `開發文件.md` 漏寫實作細節或因框架／套件限制須合理微調技術方案，**允許同步補充／修訂 `開發文件.md` 與 `決策紀錄.md`**（維持高速推進彈性），但必須嚴守三條紅線：
   - **寫入決策必讀 Skill**：凡要修改或新增任何 `決策紀錄.md` 內容，**必須先強制讀取 `.agents/skills/decision-record/SKILL.md`**，所有新增或實質調整條目一律標為 `⏳ 未審核`，且絕不覆寫既有 `✅ 已審核` 條目原文（須保留原文標記 `擬由 D-xx 取代` 再新增條目）。
   - **禁止偷降驗收標準**：嚴禁為了讓測試過關而擅自刪減業務需求、放寬驗收條件或跳過回歸測試；若確認為業務需求／規格本身有無法以微調化解的根本矛盾，仍應直接中止並寫進 `失敗報告.md` 走失敗收尾（步驟 5B）。
   - **異動與未審核必須主動回報**：開發全部 OK 後，必須重新檢查 `決策紀錄.md`，並於步驟 6 Code Review 最顯眼處主動交代「本次是否修改 `開發文件.md`／`決策紀錄.md`」及「所有 `⏳ 未審核` 決策清單」，絕不可默默修改卻不報告。

---

## 執行步驟

### 1. 非同步原子搶鎖（防多 Session 撞包）
任務鍵格式為 `<PRD編號>_<開發編號>`（例如 `01_01`），鎖檔路徑為 `docs/locks/<任務鍵>.lock`。

1. 在主工作區切到 `main` 並執行 `git pull origin main`。
2. 確認目標任務仍在 `dev/pending/` 且 `docs/locks/<任務鍵>.lock` 不存在；若不存在於 `pending/` 或已被鎖，立刻回報「已被其他 session 佔用」並結束。
3. 建立 `docs/locks/<任務鍵>.lock`，寫入以下內容：
   ```text
   task_key: <PRD編號>_<開發編號>
   task_path: <任務資料夾相對路徑>
   branch: feat/<PRD編號>_<開發編號>
   locked_at: <ISO-8601 UTC 時間，例如 2026-12-11T05:00:00Z>
   ```
4. 立刻上鎖並推送遠端搶佔：
   - `git add docs/locks/<任務鍵>.lock`
   - `git commit -m "chore(lock): 鎖定 <任務鍵>"`
   - `git push origin main`
5. **撞車處理（最多重試 3 次）**：
   - 若 `git push origin main` 被遠端拒絕：
     1. 執行 `git reset --hard origin/main` 與 `git pull origin main`。
     2. 檢查 `docs/locks/<任務鍵>.lock` 是否已存在，或目標任務已不在 `dev/pending/`：
        - **是**：代表剛剛另一台／另一個 session 搶先一步拿走，立刻回報「搶鎖失敗，已被其他 session 取得」並結束（交由 `run-pipeline` 換下一包）。
        - **否**：代表只是遠端有其他不相關的 commit，重新從步驟 3 建鎖並 push。

### 2. 建立獨立 `git worktree`
1. 在專案上一層目錄建立獨立 worktree（路徑避免與其他 session 衝突）：
   - 分支名：`feat/<任務鍵>`
   - 目錄：`../medhub-wt-<任務鍵>`
   - 指令：`git worktree add ../medhub-wt-<任務鍵> -b feat/<任務鍵> main`
2. 若該分支或 worktree 已殘留（極端狀況），先確認原因，不任意覆蓋未合併的歷史失敗分支。

### 3. 全量實作與補齊標註測試
在 worktree 目錄內：
1. 完整閱讀以下必讀檔案：
   - 目標任務的 `開發文件.md` 與 `決策紀錄.md`（兩份皆為開發與驗證依據）
   - 所屬 PRD 根目錄的 `CodeReview.md`（設計審查期建立之 **`📝 設計基準版`** 邏輯樹，作為實作路線與差異比對基準）
   - `docs/references/技術棧與環境規範.md`
   - `docs/references/CodingStyle規範.md`
   - `docs/references/決策審查與品質監控理念.md`
   - `.agents/skills/code-review/SKILL.md`（唯一 Code Review 顆粒度與 PRD 級 `CodeReview.md` 規範）
   - 相關現有程式碼
   - *(若實作過程中需要修改或新增 `決策紀錄.md`，**必須先強制讀取 `.agents/skills/decision-record/SKILL.md`**)*
2. 一次把 `開發文件.md`、`決策紀錄.md` 與 `CodeReview.md` 設計基準樹內所有功能與測試全部實作完成（功能與測試一起寫，不拘先後順序），並嚴格遵守 `CodingStyle規範.md`（包含四層架構 `Controller → UseCase → Service → Repository`、讀寫分離 `commands/queries`、跨 Boundary 呼叫鐵律、`UseCase` 以 `// 1. 2. 3.` 1:1 對齊開發文件流程圖且保持簡潔、`enums` 使用等）。
3. **測試檔案目的與註解硬規則**：
   - 測試的目的不是走形式 TDD，而是讓專案變複雜後、未來改 A 壞 B 時能讓 AI **快速定位問題並大幅省 token**。
   - **每個測試案例（test case）上方都必須寫清楚兩件事**：
     1. **測試原因／保護點**：這條測試在防什麼回歸？為什麼不能壞？
     2. **開發文件出處**：精確標明對應的開發文件路徑與章節（例：`出處：docs/prd/phase1_單一診所上線/done/01_xxx/dev/done/01_yyy/開發文件.md §4.2`）。

### 4. 閉環驗證 Loop（上限 8 次）
確認 `開發文件.md`、`決策紀錄.md` 與 `CodeReview.md` 設計基準樹對應內容皆已寫完後，正式開始閉環驗證：

```text
loop_count = 1 .. 8
├─ 檢查 1：全專案 Build 通過（實際執行編譯／建置／Lint 指令）
├─ 檢查 2：全專案測試通過（實際執行完整測試套件，不可跳過）
└─ 檢查 3：依開發文件、決策紀錄、設計基準樹與 CodingStyle規範 自行 Code Review
            ├─ 逐條對照 開發文件.md、決策紀錄.md（現行條目）與 CodeReview.md 設計基準樹確認無漏做、無偏離設計意圖、無隱藏 bug
            ├─ 確認所有將呈現於 Code Review 的 🟢 新增 / 🟡 修改 / 🔴 移除 節點皆有對應決策或需求依據；若實作期相對設計基準樹有任何改動或補充，確認已依 decision-record Skill 同步更新並標記 ⏳ 未審核（且未偷覆寫既有已審核原文）
            ├─ 逐條對照 docs/references/CodingStyle規範.md 確認四層結構、讀寫分離、跨 Boundary 鐵律、UseCase 1.2.3 步驟對應流程圖且簡潔
            └─ 確認每個新增測試案例都已標註「測試原因 + 開發文件出處」
       │
       ├─ 三項全數通過 ──> 立刻跳出 Loop（第 1 次全過就結束）→ 審查本包 決策紀錄.md 與設計基準樹差異 → 走【步驟 5A：成功收尾】
       ├─ 確認為業務需求／規格根本矛盾（不可靠合理微調細節化解） ──> 嚴禁偷降驗收標準 → 立刻停下 → 走【步驟 5B：失敗收尾】
       └─ 有實作、測試或文件細節需合理微調：
           ├─ loop_count < 8 → 修正問題（若改動決策紀錄須先讀 decision-record Skill 標為 ⏳ 未審核），loop_count + 1，重跑完整三項檢查
           └─ loop_count == 8 仍未過 → 停下 → 走【步驟 5B：失敗收尾】
```

### 5A. 成功收尾（核實更新 PRD 級 `CodeReview.md` ＋ 手動 Merge 回 `main`）
1. **核實並更新 PRD 級 `CodeReview.md`（必先強制讀取 `.agents/skills/code-review/SKILL.md`）**：
   - 在 worktree 內重新檢查本包 `決策紀錄.md` 與實際完成的程式碼，並比對設計審查期已寫入的 **`CodeReview.md` 設計基準樹**（`docs/prd/<大Phase目錄>/done/<PRD編號>_<PRD名>/CodeReview.md`）：
     - 若完全符合設計基準樹：零重工直接沿用既有中文邏輯樹，補齊真實檔案路徑與閉環驗證摘要，將本包涵蓋範圍之狀態翻為 **`✅ 實作核實版`**，並於 `## 0.` 明確記載「相對設計基準樹：無改動」。
     - 若實作期有改動設計基準樹：同步更新對應節點為真實實作結果，**並於 `## 0.` 逐條詳列「改動了哪個節點、原設計是什麼 → 改成了什麼、為什麼改、對應之 `⏳ 未審核` 決策編號」**。
   - **嚴禁自動改動 `docs/api-state/專案API現況.md`**（該檔專由審查 OK 且提測通過後手動觸發 `sync-docs`／`sync文件` 更新）。
2. 在 worktree 內將本次所有程式碼、測試、PRD 級 `CodeReview.md`（及若有必要之文件微調）提交到 `feat/<任務鍵>` 分支。
3. 回到主工作區：
   - `git checkout main`
   - `git pull origin main`
4. 手動合併分支（不使用 GitHub Actions / PR）：
   - `git merge --no-ff feat/<任務鍵> -m "feat(<任務鍵>): <任務名稱>"`
   - 若與其他並行 session 剛合併的 commit 發生衝突（含同一 PRD 的 `CodeReview.md`）：解決衝突並保留雙方完整內容後，**必須重新執行一次全專案 Build 與測試確認全過**，再完成 merge commit。
5. 刪除鎖檔並歸檔開發任務包：
   - `git rm docs/locks/<任務鍵>.lock`
   - `git mv <dev/pending/任務資料夾> <dev/done/任務資料夾>`
   - `git add -A`
   - `git commit -m "chore(pipeline): 完成 <任務鍵> 並釋放鎖檔"`
6. 推送至遠端 `main`：
   - `git push origin main`
   - 若 push 因其他 session 剛推進而被拒：執行 `git pull --no-rebase origin main`（合併後若有程式碼變動重跑一次 Build + 測試確認綠燈）再 `git push origin main`。
7. 清理 worktree 與功能分支：
   - `git worktree remove ../medhub-wt-<任務鍵>`
   - `git branch -d feat/<任務鍵>`
8. 依下方【步驟 6】規範，於對話視窗再次完整顯示紅綠燈階層 Code Review 與基準樹差異報告。

### 5B. 失敗收尾（超過 8 次或規格矛盾）
1. 在失敗的 worktree 分支將當前程式碼現場 commit 到 `feat/<任務鍵>`，**絕對不要 merge 回 `main`，也不要刪除該 worktree 與分支**（保留現場供使用者與 `failed-triage` 檢視）。
2. 回到主工作區：
   - `git checkout main`
   - `git pull origin main`
3. 在目標任務包內新增 `失敗報告.md`，清楚記錄：
   - 失敗類型（`超過 8 次閉環上限` 或 `開發文件規格矛盾`）
   - 保留的失敗分支名稱（`feat/<任務鍵>`）與 worktree 路徑
   - 各次 Loop 卡關摘要、實際錯誤訊息與根因分析
   - 若為規格矛盾，精確列出 `開發文件.md` 的矛盾章節與建議修正方向
4. 刪除鎖檔並移入失敗池：
   - `git rm docs/locks/<任務鍵>.lock`
   - `git mv <dev/pending/任務資料夾> <dev/failed/任務資料夾>`
   - `git add -A`
   - `git commit -m "chore(pipeline): 標記 <任務鍵> 失敗並釋放鎖檔"`
   - `git push origin main`（若被拒則 pull 後重試）。
5. 停下並向使用者（或 `run-pipeline`）回報失敗摘要與報告路徑。

---

### 6. 成功後必出格式：紅綠燈階層 Code Review 與基準樹差異回報（對話視窗再次顯示）

每次成功完成一包，**必須嚴格遵循 `.agents/skills/code-review/SKILL.md` 的唯一格式與顆粒度規範**，於對話視窗**再次完整顯示**本次任務包的實作核實版 Code Review（與步驟 5A 已落檔更新之 PRD 級 `CodeReview.md` 完全一致）：

- **`0. 設計基準樹差異與文件／決策體檢`**（最高優先顯示，照妖鏡核心）：
  - **相對設計審查期 `CodeReview.md` 設計基準樹有無改動**：明確回答 `無改動（100% 依原定設計基準樹實作）` 或 `有改動`（若有改動，**必須逐條列出：改動節點、原本是什麼 → 改成什麼、原因是什麼**）。
  - **文件異動宣告**：明確宣告本次是否異動 `開發文件.md`／`決策紀錄.md`。
  - **未審核決策清單**：列出本包所有仍為 `⏳ 未審核` 的決策條目（若無亦明確註記）。
- **`1. 總覽與業務分類清單`**（本次涵蓋之 API／主流程與紅綠燈）
- **`2. 紅綠燈圖例`**
- **`3. 各 API／主流程完整階層邏輯樹`**（必含操作位置、真實入口／route、中文動作 Header `取值：`／`驗證：`／`取值驗證：`、`[共用: 方法名]` 展開、以及每個增刪改節點對應的 `[D-xx]`／`[PRD]` 依據）
- **`4. Schema 變更樹`**（有改表才列，同樣套紅綠燈與依據）
- **`5. 閉環驗證摘要`**（Loop 次數、實跑 Build／Test 指令與結果、新增測試檔案清單，並附註 PRD 級 `CodeReview.md` 落檔路徑，提醒使用者待該 PRD 審查 OK 且提測通過後可手動觸發 `sync文件` 同步至 `docs/api-state/專案API現況.md`）
