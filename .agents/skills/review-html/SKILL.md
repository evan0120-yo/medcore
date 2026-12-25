---
name: review-html
description: MedHub 互動探索審查 HTML 手動生成與驗證技能。僅在使用者明確指令「生成審查 HTML」、「產出 PRD XX 的 HTML」、「review-html」或「生成專案現況 HTML」時觸發；絕不可由 coding-loop 或 run-pipeline 自動觸發。支援「RD 變更審查版（單一 PRD，讀 CodeReview.md ＋ 決策紀錄 ＋ 固定版本程式碼，產出 Review.html）」與「Leader 專案現況版（全專案，讀 專案API現況.md，產出 專案API現況.html）」。嚴格遵守零重工直接沿用上游邏輯樹、單檔離線可攜、真實瀏覽器互動驗收，以及未經使用者確認前嚴禁 commit 或 push。
---

# 互動探索審查 HTML 生成守則（review-html）

**語言規則：除專有名詞、程式碼識別字、檔名、路徑、API 名稱與技術關鍵字外，對話與 HTML 業務敘述一律使用繁體中文。**

> 本技能將 [docs/references/互動探索HTML製作規格.md](../../../docs/references/互動探索HTML製作規格.md) 與 [.agents/skills/code-review/SKILL.md](../code-review/SKILL.md) 落地為標準執行程序，服務兩大驗收情境：
> 1. **RD 變更審查版（預設，按單一 PRD）**：於 `staging` 分支完成該 PRD 全部開發包後，手動生成單檔離線 `Review.html` 供使用者完整檢閱脈絡、決策小卡、原位關鍵程式句與 IDE 原碼視窗；確認 OK 後再由使用者主動觸發 `release-main` 推進 `main`。
> 2. **Leader 專案現況版（全專案最新全景）**：於 `sync-docs` 同步最新 [docs/api-state/專案API現況.md](../../../docs/api-state/專案API現況.md) 後，手動生成無紅綠燈之全專案現況 `專案API現況.html`。

---

## 觸發嚴格限制

- **僅限手動觸發**：唯有使用者明確指示生成審查 HTML（例如「生成 PRD 01 的 HTML」、「啟動 review-html」、「產出專案現況 HTML」）時才可執行。
- **嚴禁自動觸發**：`coding-loop`、`run-pipeline`、`sync-docs` 與 `release-main` 絕不可自動呼叫本 Skill。
- **產出後嚴禁擅自 commit / push**：HTML 生成並通過真實瀏覽器自測後，**必須停在未提交狀態（uncommitted）讓使用者實際打開檢查**；待使用者明確確認 OK 後，才單獨執行 commit 與 push。

---

## 兩種模式與檔案落點（進 Git，搭配 `.gitattributes` 自動摺疊）

| 模式 | 上游資料來源 | 專案內固定落點（可進 Git 跨裝置查閱） | 對話預覽複本 |
|---|---|---|---|
| **RD 變更審查版（單一 PRD）** | 目標 PRD 之 `CodeReview.md`（須為 `✅ 實作核實版`）＋ 各開發包 `決策紀錄.md` ＋ 固定版本程式碼 | `docs/prd/<大Phase目錄>/done/<PRD編號>_<PRD名>/Review.html` | 同步輸出至對話 Artifact（`UserFacing: true`）方便當下點擊預覽 |
| **Leader 專案現況版（全專案）** | `docs/api-state/專案API現況.md`（無紅綠燈）＋ 有效決策紀錄 | `docs/api-state/專案API現況.html` | 同步輸出至對話 Artifact（`UserFacing: true`）方便當下點擊預覽 |

> 註：根目錄 `.gitattributes` 已將上述產出路徑標記為 `linguist-generated=true`，GitHub Compare／Diff 介面會自動摺疊，不干擾程式碼審查；仍**嚴禁**將任何外部專案的參考 `.html` 檔放入本專案。

---

## 執行步驟（嚴格依序）

### 步驟 1：強制必讀規範與鎖定模式／固定版本
1. **必先完整讀取**：
   - `docs/references/互動探索HTML製作規格.md`（HTML 版面、互動行為、原位切換、IDE 原碼視窗、紫色共用跳轉、離線單檔與驗收契約）
   - `.agents/skills/code-review/SKILL.md`（唯一邏輯樹顆粒度、動作 Header 與紅綠燈語意）
   - `docs/references/決策審查與品質監控理念.md`（防幻覺／防降智照妖鏡理念）
2. 確認本次模式（未特別指名時預設為 **RD 變更審查版**）與目標 PRD，並記錄當前固定版本分支與 commit hash（通常為 `staging`，若剛完成 `01` 位於 `main` 亦可對齊當前最新 commit）。

### 步驟 2：前置健檢（發現缺漏或未審核必先揭露！）
1. **RD 變更審查版健檢**：
   - 讀取目標 PRD 的 `CodeReview.md`：確認核實狀態為 **`✅ 實作核實版`**。若仍為 `📝 設計基準版` 或缺少檔案，**立刻停下告知使用者**，不可拿未實作的設計樹冒充實作審查 HTML。
   - 掃描該 PRD 的 `dev/{draft,pending,done,failed}/`：若尚有開發包未完成（留在 `draft/`、`pending/`、`failed/`），明確向使用者揭露目前僅收錄已完成包並確認是否仍要先行產出。
   - 掃描所有開發包的 `決策紀錄.md`：若有任何 `⏳ 未審核`、`擬由 D-xx 取代` 或 `CodeReview.md` 標記 `⚠️ 缺少依據`，必須主動列出清單，並於 HTML 對應節點與小卡**醒目標示「⚠️ 未經審核決策」或「⚠️ 缺少依據」**（絕不替 AI 補編理由）。
2. **Leader 專案現況版健檢**：
   - 確認 `docs/api-state/專案API現況.md` 已透過 `sync-docs` 同步至欲呈現之最新 PRD 進度；若發現最新已完成 PRD 尚未 `sync文件`，先提醒使用者確認是否先同步。

### 步驟 3：零重工沿用邏輯樹 ＋ 對齊固定版本程式碼組裝單檔 HTML
嚴格遵守 `互動探索HTML製作規格.md` 與 `code-review` 零重工鐵律：
1. **零重工直接沿用上游樹**：
   - 先核對上游 `CodeReview.md`（或 `專案API現況.md`）的業務分類、API 清單、動作 Header（`取值：`／`驗證：`／`取值驗證：`）、邏輯路徑與固定版本程式碼一致 → **檢驗 OK 即直接 Copy 沿用中文邏輯樹與決策編號，嚴禁重頭思考改寫新樹**（僅當檢驗確實發現與程式碼脫節時才修正並回報）。
2. **補齊 HTML 專屬互動層（依 `互動探索HTML製作規格.md` §1～§4）**：
   - **前三層清單＋完整麵包屑路徑**：業務大類 → 功能清單 → API 清單一律用清單呈現；頂部永遠顯示可點擊返回任一祖先層且記住位置之 `<a href>` 麵包屑。
   - **中央 API 概念圖解**：具體輸入與分支結果之目前流程（藍／灰／綠，不混用變更紅綠燈）＋ 相鄰「原先做法 → 需求／問題 → 這次處理」與可捲動／記位置區塊。
   - **右側 Code Review 抽屜（預設收起）**：
     - 含「Code Review / Table Schema」分頁，關閉抽屜僅收起至右側並保留模式與捲動位置。
     - **同位置中英切換（RD 版）**：中英文共用 UID、節點數、父子結構與排序，同一 grid cell 切換前後座標與捲動差為 0。
     - **單行精選關鍵程式句＋IDE 風格唯讀原碼視窗（RD 版）**：每個執行節點（`code`）對齊固定版本真實程式碼精選 1 行（不機械抓 `try {` 或純裝飾器），點擊開啟 IDE 原碼視窗顯示完整方法／檔案、真實行號、語法高亮與本節點標示行。
     - **紫色共用方法行內跳轉**：沿用 `[共用: 方法名]` 行內展開步驟，附紫色其他呼叫端連結（hover/focus 兩行預覽、點擊跳至目標 API 同方法入口、返回恢復原位置）。
     - **3 Block 決策小卡＋需求／快取／外部副作用獨立小卡**：完整呈現 `Block 1`（核心結論／使用者口吻）、`Block 2`（討論脈絡摘要）、`Block 3`（額外備註，為「無」可輕量隱藏），以正常 Markdown 排版渲染而非塞 `<pre>`。
   - **單檔離線零依賴**：CSS、JS、JSON 資料、決策與原碼全數內嵌單一 HTML（JSON 內 `<` 安全轉義防 `</script>` 截斷），零 CDN、零外部字型、零 fetch／localhost 依賴。
3. **寫出檔案**：
   - 寫入專案內固定落點（`docs/prd/.../<PRD>/Review.html` 或 `docs/api-state/專案API現況.html`）。
   - 同步寫入一份對話 Artifact（`UserFacing: true`, `RequestFeedback: false`）供使用者於對話視窗直接預覽。

### 步驟 4：真實瀏覽器離線自動化驗證（對齊 `互動探索HTML製作規格.md` §5）
必以真實 headless 瀏覽器（Playwright + Chromium）直接開啟本地 `file://` 生成之 HTML 驗證：
1. **離線與零錯誤**：0 `console.error`、0 `pageerror`、0 外部網路請求。
2. **內容與統計**：每支 API 有且僅有一棵完整樹（含操作位置與真實 route），分開統計 `code`／`note`／`context` 節點，原碼行號與固定版本檔案一致。
3. **全互動實測**：
   - 前三層清單進入各支 API、完整路徑麵包屑跳轉返回
   - 抽屜開關與收起續讀、Code Review／Table Schema 分頁切換
   - RD 版中文／程式碼原位切換（量測切換前後節點 `getBoundingClientRect().top` 與捲動差為 0）
   - IDE 原碼視窗開關與行號標示
   - 紫色共用連結預覽、跳轉與返回原位
   - 決策小卡展開、桌面（1440px）與窄螢幕（390px）無異常整頁橫向溢出
- 若任一項驗證失敗，修正後重跑驗證直到 100% 通過。

### 步驟 5：回報驗收摘要並停下等使用者確認（嚴禁擅自 commit / push）
1. 清楚回報：
   - 產出模式、固定版本分支與 commit hash、檔案路徑與對話預覽 Artifact
   - 收錄 API 總數、各類節點統計（`code`/`note`/`context`）、未收錄／pending 邊界說明
   - 決策體檢結果（是否全數 `✅ 已審核`、有無 `⚠️ 未經審核決策` 或 `⚠️ 缺少依據`）
   - 真實瀏覽器離線實測驗證清單結果
2. **硬煞車（不自動 commit / push）**：
   - 明確告知使用者：`Review.html`（或 `專案API現況.html`）目前留在工作區未提交，等你打開確認滿意後，再由你指示：
     - 獨立 commit 並推至當前分支（`docs(review-html): 生成 PRD <編號> 互動探索審查 HTML`）；
     - 若整份 PRD 在 `staging` 上皆已確認 OK，即可接著手動喊出「推到 `main`」（觸發 `release-main`）！
