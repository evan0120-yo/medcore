---
name: review-html
description: MedHub 互動探索審查 HTML 手動生成與驗證技能。僅在使用者明確指令「生成審查 HTML」、「產出 PRD XX 的 HTML」、「review-html」或「生成專案現況 HTML」時觸發；絕不可由 coding-loop 或 run-pipeline 自動觸發。支援「RD 變更審查版（單一 PRD，讀 CodeReview.md ＋ 決策紀錄 ＋ 固定版本程式碼，產出 Review.html）」與「全專案現況版（全專案，讀 專案API現況.md ＋ 歷代決策紀錄 ＋ PROJECT_PLAN.md，產出 專案API現況.html）」。嚴格遵守零重工直接沿用上游邏輯樹、呼叫分層無跳行覆蓋、單檔離線可攜、真實瀏覽器互動驗收，以及未經使用者確認前嚴禁 commit 或 push。
---

# 互動探索審查 HTML 生成守則（review-html）

**語言規則：除專有名詞、程式碼識別字、檔名、路徑、API 名稱與技術關鍵字外，對話與 HTML 業務敘述一律使用繁體中文。**

> 本技能將兩份 HTML 權威規格文件——[互動探索HTML概念與原則.md](../../../docs/references/互動探索HTML概念與原則.md)（概念與原則）與 [互動探索HTML詳細設計.md](../../../docs/references/互動探索HTML詳細設計.md)（區塊、互動、元件與視覺詳細設計），以及 [.agents/skills/code-review/SKILL.md](../code-review/SKILL.md) 落地為標準執行程序，服務兩大獨立情境：
> 1. **單一 PRD 變更審查版（預設，`Review.html`）**：於 `staging` 完成該 PRD 全部開發包後手動生成，讓使用者一眼檢閱「這份 PRD 改了什麼」、核對每段程式碼與決策依據是否齊全；確認 OK 後再於 `staging` 執行 `sync-docs` 同步至 `專案API現況.md`。
> 2. **全專案現況版（`專案API現況.html`）**：全專案唯一一份最新現況全景，於 `staging` 完成 `sync-docs` 更新 `專案API現況.md` 後手動產出／更新，依「業務功能大類」呈現已實作進度與後續規劃，拔除增刪改紅綠燈並保留紫色共用與右側決策演進分頁；雙版皆於 `staging` 確認無誤後，再由使用者主動觸發 `release-main` 單向發布至 `main`。

---

## 觸發嚴格限制

- **僅限手動觸發**：唯有使用者明確指示生成審查 HTML（例如「生成 PRD 01 的 HTML」、「啟動 review-html」、「產出專案現況 HTML」）時才可執行。
- **嚴禁自動觸發**：`coding-loop`、`run-pipeline`、`sync-docs` 與 `release-main` 絕不可自動呼叫本 Skill。
- **產出後嚴禁擅自 commit / push**：HTML 生成並通過自動化與真實瀏覽器驗證後，**必須停在未提交狀態（uncommitted）讓使用者實際打開檢查**；待使用者明確確認 OK 後，才單獨執行 commit 與 push。

---

## 兩種模式與檔案落點（進 Git，搭配 `.gitattributes` 自動摺疊）

| 模式 | 上游資料來源 | 專案內固定落點 | 入口層級與特色 |
|---|---|---|---|
| **單一 PRD 變更審查版** | 目標 PRD `CodeReview.md`（須為 `✅ 實作核實版`）＋各開發包 `決策紀錄.md`＋固定版本程式碼 | `docs/prd/<大Phase目錄>/done/<PRD編號>_<PRD名>/Review.html` | **2 層清單（本 PRD 功能清單 → API 清單）→ 單支 API**；帶完整紅綠燈、紫色共用分頁、區塊單顆 `決策依據` 合成單份 3-Block 彈窗 |
| **全專案現況版** | `docs/api-state/專案API現況.md`（或使用者指定試產分支現況）＋有效與歷代 `決策紀錄.md`＋`PROJECT_PLAN.md`＋原碼 | `docs/api-state/專案API現況.html` | **3 層清單（業務功能大類全景 → 功能群組 → API 清單）→ 單支 API**；**無紅綠燈、保留紫色共用分頁**；節點附現行一句話結論＋右側新開 `📘 決策演進分頁` |

> 註：根目錄 `.gitattributes` 已將兩處正式產出路徑標記為 `linguist-generated=true`；外部專案的參考 `.html` 檔維持不放入本專案。

---

## 執行步驟（嚴格依序）

### 步驟 1：強制必讀三份核心文件與鎖定固定版本
1. **必先完整讀取**：
   - `docs/references/互動探索HTML概念與原則.md`（雙版本分工、閱讀原則、雙層決策哲學與驗收準則）
   - `docs/references/互動探索HTML詳細設計.md`（4 段整頁骨架、雙版本清單設計、右側多分頁抽屜、IDE 區塊高亮與視覺 Token）
   - `.agents/skills/code-review/SKILL.md`（唯一邏輯樹顆粒度、呼叫分層、無跳行覆蓋與 `⚠️ 缺少依據` 規範）
   - `docs/references/決策審查與品質監控理念.md`（防幻覺／防降智照妖鏡理念）
2. 確認本次模式與目標 PRD，記錄當前固定版本分支與 commit hash。

### 步驟 2：前置健檢（發現缺漏或未審核必先揭露）
1. **單一 PRD 變更審查版健檢**：
   - 讀取目標 PRD 的 `CodeReview.md`：確認核實狀態為 **`✅ 實作核實版`**。若仍為 `📝 設計基準版` 或缺少檔案，立刻停下告知使用者。
   - 掃描該 PRD 的 `dev/{draft,pending,done,failed}/`：若有開發包尚未歸檔 `done/`，主動向使用者揭露收錄邊界。
   - 掃描所有開發包的 `決策紀錄.md`：若有任何 `⏳ 未審核`、`擬由 D-xx 取代` 或**非 `[Controller]`** 之程式碼實作節點查無明文依據，主動列出並於 HTML 醒目標示 `⚠️ 決策依據（未審核）` 或 `⚠️ 缺少依據`（不代補編理由、不湊無關 `D-xx`；`[Controller]` 層因屬薄 HTTP 轉接全面免掛技術決策依據與缺口標記，仍保留對應之綠色 `PRD 依據`）。
2. **全專案現況版健檢**：
   - 檢查 `docs/api-state/專案API現況.md` 與各 PRD 實作狀態；標準順序為先於 `staging` 跑完 `sync-docs` 再依最新 `專案API現況.md` 產出正式版，若尚有已完成 PRD 未經 `sync-docs` 同步，必先主動提醒使用者確認要先補跑 `sync-docs` 還是先出試產預覽。
   - 讀取 `PROJECT_PLAN.md` 與 `docs/prd/` 確認所有未開發業務功能大類的真實規劃落點（大 Phase／PRD 編號或排程未定）。

### 步驟 3：零重工沿用邏輯樹 ＋ 依詳細設計組裝單檔 HTML
嚴格遵守「零重工沿用」與 `互動探索HTML詳細設計.md` 全部結構規格：
1. **零重工檢驗並沿用上游邏輯樹**：
   - 核對上游 `CodeReview.md`（或 `專案API現況.md`）與固定版本原始碼：檢查呼叫分層（`1 Middleware/Guard/Controller → 2 單一主 UseCase → 3 緊貼呼叫點的 Domain Service`，不展開 Repository）與連續區塊覆蓋（所有 `# N.` 步驟與實質語句區塊皆對應精確 `[blockStart..blockEnd]`、零漏行）。
   - 檢驗 OK 直接沿用；若發現上游遺漏或錯置，修正並同步回報（必要時回寫 `CodeReview.md`）。
2. **嚴格對齊詳細設計骨架（4 段整頁結構）**：
   - `Topbar` → 唯一工作台 `BLOCK 01`（`<h1>` 主標＋完整 `<a href>` 麵包屑＋動態清單／單支 API 頁）→ `SOURCES` → `Footer`。
   - **PRD 審查版**：第 1 層直進本 PRD 功能清單（不混列其他 PRD）；右側抽屜帶紅綠燈圓點、頂部獨立審核橫幅（`全數 ✅ 已審核`／`⚠️ X 條尚未審核 · Y 處缺少依據`）、瀏覽器式頂部多分頁列（青 API＋紫共用元件）、非 `[Controller]` 節點顯示單顆純名稱按鈕 `決策依據`／`PRD 依據`（點開合成唯一一份 3-Block 卡片並附 `D-xx` 與原檔出處；`[Controller]` 行全面不顯示 `決策依據` 與 `⚠️ 缺少依據` 按鈕，但保留對應綠色 `PRD 依據`）、`0px` 中英原位切換與 IDE 整段區塊高亮（`.ide-line-in-block` ＋ `.ide-line-active`）。
   - **全專案現況版**：第 1 層依業務功能大類分類（含進度篩選膠囊與規劃落點）；右側抽屜拿掉增刪改紅綠燈（改中性圓點），保留紫色共用分頁；每個非 `[Controller]` 決策節點旁顯示一行現行簡短結論與 `決策依據 ↗` 按鈕，點擊於右側抽屜頂部新開藍色 **`📘 決策演進分頁`**（單一現行定案＋跨 Phase 時間軸變化過程＋AI 驗證出處檔案；`[Controller]` 行全面不顯示 `決策依據 ↗`、單行結論與 `⚠️ 缺少依據`，但保留對應綠色 `PRD 依據`）。
3. **單檔離線封裝**：CSS、JS、JSON（`<` 轉義為 `\u003c`）、決策、PRD 摘錄與驗證原碼全數內嵌，零外部資源依賴；寫入專案固定落點並視需要同步寫入對話 Artifact 預覽。

### 步驟 4：自動化不變量與離線瀏覽器驗證
必執行腳本驗證＋離線實測：
1. **資料與覆蓋不變量**：
   - 腳本檢查 JS 語法無錯、靜態 DOM ID 齊全、0 殘留死符號。
   - 確認每支 API 嚴格滿足呼叫分層連續性、`0` 個 Repository 展開、`methodStart <= blockStart <= line <= blockEnd <= methodEnd`、`0` 個跳過或合併的 `# N.` 編號步驟；所有 `[Controller]` 節點均不含 `decisionIds`／`missingBasis`（全專案版亦不含 `oneLiner`，保留既有 `prdKeys`），且每個非 `[Controller]` 執行節點皆有明文依據或明確標示 `⚠️ 缺少依據`。
   - PRD 版確認無其他 PRD 領域清單且 `openNodeDecisionsModal` 合成單一份 3-Block；全專案版確認業務功能大類無 PRD 編號命名、無紅綠燈 diff、保留紫色共用分頁且具備 `renderDecisionEvolutionTab`。
2. **真實瀏覽器離線實測（`file://`）**：
   - 0 `console.error`、0 `pageerror`、0 外部網路請求。
   - 驗證外層清單進入單支 API、麵包屑返回、抽屜收起續讀、頂部多分頁開關切換（API／共用／決策演進）、中英原位切換 `0px` 位移、IDE 區塊高亮與切換完整檔案、合併 3-Block 彈窗／決策演進分頁、桌面（1440px）與行動版（390px）無整頁橫向溢出。

### 步驟 5：回報驗收摘要並停下等使用者確認（嚴禁擅自 commit / push）
1. 清楚回報：模式、固定版本 commit、檔案路徑、收錄 API 與節點統計、決策體檢結果（含所有 `⏳ 未審核` 或 `⚠️ 缺少依據` 項目）與驗證結果。
2. **硬煞車**：保留未提交狀態讓使用者實際打開檢查；待使用者明確確認後，才依指示獨立 commit 推送或進入 `release-main`。
