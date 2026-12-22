---
name: coding-loop
description: MedHub 單包閉環開發與驗證執行層（Worker）。由 run-pipeline 調度呼叫，或於使用者明確指名開發某一包 pending 開發文件時執行。負責非同步搶鎖、建立 git worktree、只讀開發文件實作與補齊標註測試、最多 8 次閉環驗證、成功手動 merge 回 main 並輸出紅綠燈階層 Code Review，失敗保留分支並移入 failed 池。日常討論絕對不要觸發。
---

# 單包閉環開發守則（coding-loop）

**語言規則：除程式碼識別字、路徑、API 名稱與技術關鍵字外，一律使用繁體中文撰寫回報與註解。**

## 黃金原則

1. **只讀 `開發文件.md`，不讀 `決策紀錄.md`**（決策紀錄是給未來互動探索 HTML 用的，實作與驗證階段不讀以省 token）。
2. **使用獨立 `git worktree`**，所有開發與測試都在 worktree 進行；成功後**手動下 git 指令 merge 回 `main`**（不用 GitHub Actions、不用等人工審核 PR）。
3. **一次全寫完再進閉環**：先依照 `開發文件.md` 把全部功能與測試實作完畢，再進入閉環驗證；開發過程因除錯需要可小跑局部指令，但**不要寫一點就跑整套全量驗證**。
4. **嚴禁偷改開發文件**：閉環過程中若確認是 `開發文件.md` 本身有矛盾或漏寫導致無法實作，**絕對不能**為了讓驗證通過而擅自修改開發文件；應直接中止並寫進 `失敗報告.md` 走失敗收尾回報給使用者。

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
   - 目標任務的 `開發文件.md`（不讀 `決策紀錄.md`）
   - `docs/references/技術棧與環境規範.md`
   - `docs/references/CodingStyle規範.md`
   - 相關現有程式碼
2. 一次把 `開發文件.md` 內所有功能與測試全部實作完成（功能與測試一起寫，不拘先後順序），並嚴格遵守 `CodingStyle規範.md`（包含四層架構 `Controller → UseCase → Service → Repository`、讀寫分離 `commands/queries`、跨 Boundary 呼叫鐵律、`UseCase` 以 `// 1. 2. 3.` 1:1 對齊開發文件流程圖且保持簡潔、`enums` 使用等）。
3. **測試檔案目的與註解硬規則**：
   - 測試的目的不是走形式 TDD，而是讓專案變複雜後、未來改 A 壞 B 時能讓 AI **快速定位問題並大幅省 token**。
   - **每個測試案例（test case）上方都必須寫清楚兩件事**：
     1. **測試原因／保護點**：這條測試在防什麼回歸？為什麼不能壞？
     2. **開發文件出處**：精確標明對應的開發文件路徑與章節（例：`出處：docs/prd/phase1_單一診所上線/done/01_xxx/dev/done/01_yyy/開發文件.md §4.2`）。

### 4. 閉環驗證 Loop（上限 8 次）
確認 `開發文件.md` 全部內容皆已寫完後，正式開始閉環驗證：

```text
loop_count = 1 .. 8
├─ 檢查 1：全專案 Build 通過（實際執行編譯／建置／Lint 指令）
├─ 檢查 2：全專案測試通過（實際執行完整測試套件，不可跳過）
└─ 檢查 3：依開發文件與 CodingStyle規範 自行 Code Review
            ├─ 逐條對照 開發文件.md 確認無漏做、無偏離、無隱藏 bug
            ├─ 逐條對照 docs/references/CodingStyle規範.md 確認四層結構、讀寫分離、跨 Boundary 鐵律、UseCase 1.2.3 步驟對應流程圖且簡潔
            └─ 確認每個新增測試案例都已標註「測試原因 + 開發文件出處」
       │
       ├─ 三項全數通過 ──> 立刻跳出 Loop（第 1 次全過就結束）→ 走【步驟 5A：成功收尾】
       ├─ 確認為開發文件本身矛盾／漏寫 ──> 嚴禁偷改開發文件 → 立刻停下 → 走【步驟 5B：失敗收尾】
       └─ 有實作或測試問題：
           ├─ loop_count < 8 → 修正問題，loop_count + 1，重跑完整三項檢查
           └─ loop_count == 8 仍未過 → 停下 → 走【步驟 5B：失敗收尾】
```

### 5A. 成功收尾（手動 Merge 回 `main`）
1. 在 worktree 內將本次所有程式碼與測試提交到 `feat/<任務鍵>` 分支。
2. 回到主工作區：
   - `git checkout main`
   - `git pull origin main`
3. 手動合併分支（不使用 GitHub Actions / PR）：
   - `git merge --no-ff feat/<任務鍵> -m "feat(<任務鍵>): <任務名稱>"`
   - 若與其他並行 session 剛合併的 commit 發生衝突：解決衝突後，**必須重新執行一次全專案 Build 與測試確認全過**，再完成 merge commit。
4. 刪除鎖檔並歸檔開發任務包：
   - `git rm docs/locks/<任務鍵>.lock`
   - `git mv <dev/pending/任務資料夾> <dev/done/任務資料夾>`
   - `git add -A`
   - `git commit -m "chore(pipeline): 完成 <任務鍵> 並釋放鎖檔"`
5. 推送至遠端 `main`：
   - `git push origin main`
   - 若 push 因其他 session 剛推進而被拒：執行 `git pull --no-rebase origin main`（合併後若有程式碼變動重跑一次 Build + 測試確認綠燈）再 `git push origin main`。
6. 清理 worktree 與功能分支：
   - `git worktree remove ../medhub-wt-<任務鍵>`
   - `git branch -d feat/<任務鍵>`
7. 依下方【步驟 6】格式，輸出「紅綠燈階層 Code Review」。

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

### 6. 成功後必出格式：紅綠燈階層 Code Review（對話視窗輸出）

每次成功完成一包，**必須**在對話視窗依以下結構輸出，讓使用者一眼看懂你做了什麼：

1. **開頭總覽**：一句話總結本次做了什麼＋涵蓋的 API／功能清單與燈號：
   ```text
   01｜POST /api/xxx   功能簡稱   🟢 新增
   02｜PUT  /api/yyy   功能簡稱   🟡 修改
   ```
2. **圖例（固定語意）**：
   ```text
   🟢 新增：本次新增的檔案、方法、欄位、參數、資料表或邏輯
   🟡 修改：既有東西仍存在，但簽章、責任或行為被改變
   🔴 移除：本次 diff 中真的被刪除
   ⛔ 不再走：程式或舊路徑仍存在，但新流程不再使用
   ⚪ 沿用：本次沒有改，為了看懂完整路徑才顯示
   ⚠️ 發現：Code Review 找到的風險、矛盾或待留意行為
   ```
3. **每支 API / 主流程的完整階層樹**（從操作位置 → 真實入口/route → 依序執行的關鍵步驟 → 回傳與副作用）：
   ```text
   操作位置：<角色／頁面操作入口>
   └─ 🟢 新增｜POST /api/example/path [模組名]
      ├─ 🟢 新增｜步驟一：驗證條件與失敗結果
      ├─ ⚪ 沿用｜步驟二：沿用的既有查詢或檢查
      ├─ 🟡 修改｜步驟三：關鍵處理與寫入
      │  ├─ 🟢 新增｜子分支 A → 結果
      │  └─ 🟢 新增｜子分支 B → 結果
      └─ 🟢 新增｜回傳與副作用（事件／快取／回應內容）
   ```
4. **Schema 變更樹**（有改表才列，同樣套紅綠燈）。
5. **閉環驗證摘要**：共跑幾次 Loop（例：`Loop 1/8 一次通過`）、實際執行的 Build／Test 指令與結果、新增測試檔案清單。
