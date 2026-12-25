---
name: sync-docs
description: 「sync文件」手動觸發同步工具。僅在使用者明確指令「sync文件」、「同步文件」、「同步最新 API 狀態」或透過按鈕（如 AgentDock）觸發時執行；絕對不要由 coding-loop 或 run-pipeline 自動觸發。負責檢驗審查 OK 且提測通過之 PRD 的 CodeReview.md 與決策紀錄，發現任何缺漏、未審核決策或衝突必先停下來發問；全數確認後零重工直接沿用邏輯樹並拔掉紅綠燈，合併同步至全專案唯一的 docs/api-state/專案API現況.md。
---

# 同步最新 API 狀態文件守則（sync-docs｜sync文件）

**語言規則：除專有名詞、程式碼識別字、檔名、路徑、API 名稱與技術關鍵字外，一律使用繁體中文撰寫。**

## 觸發嚴格限制

- **僅限手動觸發**：唯有使用者明確喊出「`sync文件`」、「同步文件」、「PRD XX 提測過了，幫我同步最新 API 狀態」，或由外部按鈕觸發時才可執行。
- **嚴禁自動執行**：`coding-loop`、`run-pipeline` 合併回 `staging` 或 `release-main` 發布至 `main` 時，**絕對禁止**自動呼叫本 Skill 或主動改動 `docs/api-state/專案API現況.md`。

## 核心原則

1. **零重工（檢驗 OK 直接 Copy 並拔紅綠燈）**：
   - 嚴禁重讀程式碼重新思考生成一棵新邏輯樹！
   - 依 `.agents/skills/code-review/SKILL.md` 檢驗目標 PRD 的 `CodeReview.md` 顆粒度與格式 OK 後，**直接 Copy 沿用其業務分類、中文邏輯樹、動作 Header、輸入／回傳摘要與決策依據**，僅拔掉紅綠燈變更標記並合併成最新系統現況。
2. **發現有缺、有未審核、或任何不確定 → 必先停下來發問**：
   - 絕不自行腦補、不猜測、不硬覆蓋！凡遇到前置健檢異常或合併語意模糊處，立刻條列問題（附你的建議與建議原因）請使用者拍板後再繼續。
3. **純業務邏輯現況（零程式碼雜訊）**：
   - `docs/api-state/專案API現況.md` 的主要讀者是 **PM（與 PM 的 AI，輔助精準開新需求）** 以及未來 **Leader 專案現況版互動探索 HTML**，因此**不放底層程式碼片段**，也不殘留任何紅綠燈變更符號。

---

## 執行步驟

### 步驟 1：同步遠端並鎖定目標 PRD
1. 切至 `main` 並執行 `git pull origin main`（若有 remote）。
2. 讀取：
   - `.agents/skills/code-review/SKILL.md`（作為檢驗基準）
   - `docs/api-state/專案API現況.md`（現有最新狀態與已同步紀錄表）
3. 確認目標 PRD：
   - 若使用者已點名（如「PRD 01」）：定位 `docs/prd/<大Phase目錄>/done/<PRD編號>_<PRD名>/CodeReview.md`。
   - 若使用者未指定（例如直接按「sync文件」按鈕）：掃描全專案所有 `docs/prd/phase*/done/*/CodeReview.md`，比對 `docs/api-state/專案API現況.md` 的同步紀錄表，列出「尚未同步」或「上次同步後又有新更新」的 PRD 清單，先向使用者確認本次要同步哪幾份。

### 步驟 2：完整前置健檢（有任何異常立刻停下發問！）
逐項檢查目標 PRD，**只要命中任一項，不可直接寫入 `專案API現況.md`，必須列出清單向使用者發問（皆附建議與原因）**：

1. **檢查 `CodeReview.md` 是否存在、完整且已升級為 `✅ 實作核實版`**：
   - 若該 PRD 尚無 `CodeReview.md`、明顯缺章節，或檔頭核實狀態仍停在 **`📝 設計基準版`**（代表尚未完成 `coding-loop` 實作核實）→ 立刻停下提醒並詢問，絕不可把尚未實作的設計樹誤同步成系統現況。
2. **檢查開發任務包是否全數完成**：
   - 掃描該 PRD 的 `dev/{draft,pending,done,failed}/`：若仍有任務包停留在 `draft/`、`pending/`、`failed/`，或 `CodeReview.md` 檔頭的「已收錄開發任務包」漏列了已在 `done/` 的包 → 停下提醒並詢問要等全包完成再同步，還是先同步目前進度。
3. **檢查決策紀錄是否仍有 `⏳ 未審核`（防降智／幻覺流入現況）**：
   - 掃描該 PRD 底下所有開發包的 `決策紀錄.md`：若仍有任何 `審核狀態：⏳ 未審核` 或 `擬由 D-xx 取代` 條目 → 逐條列出提醒使用者確認，絕不默默把未審核決策同步成正式現況。
4. **檢驗 `CodeReview.md` 顆粒度與品質（對照 `code-review` Skill）**：
   - 檢查是否有 `⚠️ 缺少依據`、未解決的 `⚠️ 發現`、或明顯違背「一支 API 一棵連續樹／動作 Header／增刪改皆有依據」的缺陷 → 若有，明確指出段落並詢問要直接修正還是帶過。
5. **檢查與既有 `docs/api-state/專案API現況.md` 的合併衝突或模糊處**：
   - 若某 `🟡 修改`、`🔴 移除` 或 `⛔ 不再走` 在現況檔中找不到對應原節點，或兩邊業務分類／route 歸屬出現歧義 → 停下向使用者確認正確歸屬與合併方式。

### 步驟 3：零重工合併同步至 `docs/api-state/專案API現況.md`
全數健檢通過（或使用者已明確回覆拍板所有疑問）後，將目標 PRD 的 `CodeReview.md` 直接沿用合併至 `docs/api-state/專案API現況.md`：

1. **紅綠燈拔除與合併轉換規則**：
   - `🟢 新增｜<步驟>` → 拔除 `🟢 新增｜`，直接併入對應位置（原樣保留中文動作 Header、步驟文字與決策編號）。
   - `🟡 修改｜<步驟>` → 拔除 `🟡 修改｜`，直接以最新步驟文字覆蓋原現況節點。
   - `⚪ 沿用｜<步驟>` → 拔除 `⚪ 沿用｜`，原樣保留。
   - `🔴 移除｜<步驟>` 與 `⛔ 不再走｜<步驟>` → 從「最新完整邏輯樹」與「最新 Schema」中移除該過時節點／欄位（歷史變更仍完整留存於各 PRD 的 `CodeReview.md` 與 `決策紀錄.md`）。
   - `⚠️ 發現` → 僅於確認為仍須留意的系統現況限制時轉為一般「備註」，否則確認已解後移除。
2. **總覽與結構同步**：
   - 更新 `## 1. 全專案業務分類與功能／API 總覽`（不帶紅綠燈，改標註來源 PRD 編號如 `PRD 01`）。
   - 更新 `## 2. 各 API／主流程最新完整邏輯樹`（結構與 `CodeReview.md` 相同，僅無紅綠燈；決策編號統一保留跨 PRD 可追溯格式如 `[01_01/D-07]`）。
   - 更新 `## 3. 最新資料表 Schema 總覽`（同樣拔掉紅綠燈，反映資料庫最新結構）。
   - 確認**不殘留任何紅綠燈符號**，且**不插入底層程式碼區塊**。
3. **更新同步追蹤紀錄**：
   - 於 `docs/api-state/專案API現況.md` 檔頭「同步紀錄表」新增或更新本次 PRD 同步紀錄（PRD 編號、涵蓋開發包、同步日期、來源 `CodeReview.md` 連結）。
   - 將目標 PRD `CodeReview.md` 檔頭的「同步狀態」更新為 `✅ 已於 YYYY-MM-DD 同步至 docs/api-state/專案API現況.md`。

### 步驟 4：呈現同步結果並確認是否推送
1. 清楚向使用者回報本次同步摘要（新增了哪些 API／主流程、更新了哪些邏輯、移除了哪些過時路徑、Schema 變動摘要）。
2. 詢問使用者確認內容無誤後，再依使用者確認於 `main` 執行提交推送，並同步回 `staging` 保持雙分支一致：
   - `git add docs/api-state/專案API現況.md <目標PRD>/CodeReview.md`
   - `git commit -m "docs(api-state): 同步 PRD <PRD編號> 至最新 API 現況"`
   - `git push origin main`
   - 若遠端已有 `staging` 分支：切至 `staging` 同步最新 `main`（`git checkout staging && git pull origin staging && git merge --no-edit main && git push origin staging`），確保 `staging` 立即擁有最新 `專案API現況.md` 與 `CodeReview.md` 同步標記。
3. 回報完成（可順便提醒使用者日後如需 Leader 視角全景，可手動觸發 `review-html` 生成 `docs/api-state/專案API現況.html`），**嚴格遵守不擅自推進其他開發或 PRD 階段**。
