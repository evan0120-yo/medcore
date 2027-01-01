---
name: release-main
description: MedHub 正式分支發布守則（staging → main）。嚴格限制：僅在使用者於 staging 完成審查 HTML、sync文件與相關驗證確認皆 OK、並明確指令「推到 main」、「把 staging 合併進 main」或「release-main」時才可執行；絕不可由 coding-loop、run-pipeline、review-html 或 sync-docs 自動觸發。負責前置健檢（工作區乾淨、決策審核狀態、CodeReview 實作核實、Review.html 與專案 API 現況同步狀態）、執行 staging → main 單向合併推送，並將 staging 對齊最新 main 節點。
---

# 正式分支發布守則（release-main｜staging → main）

**語言規則：除專有名詞、程式碼識別字、檔名、路徑、API 名稱與技術關鍵字外，一律使用繁體中文撰寫。**

## 觸發嚴格限制

- **純手動觸發**：唯有使用者在 `staging` 上完成開發驗收、審查 HTML 確認（及依需要完成 `sync-docs` 與 `專案API現況.html` 更新）、並**明確下達發布指令**（如「OK 推到 main」、「把 staging 合併進 main」、「執行 release-main」）時才可啟動。
- **嚴禁自動觸發**：任何其他 Skill（`coding-loop`、`run-pipeline`、`review-html`、`sync-docs`、`prd-workflow`、`dev-doc-workflow`）皆**嚴禁**自動將 `staging` 推進 `main`。
- **純單向收官發布**：本 Skill 專注完成 `staging → main` 單向發布與雙分支對齊，**不會自動修改 `docs/api-state/專案API現況.md` 或 HTML**；前置健檢時會主動檢查是否已完成 `sync-docs` 與全專案現況 HTML 更新，若有未同步會先提醒確認。

---

## 執行步驟（嚴格依序）

### 步驟 1：同步遠端與發布前安全健檢
1. 確認主工作區乾淨（`git status` 無未提交變更）；若有未提交檔案（例如剛生成尚未 commit 的 `Review.html`、`專案API現況.md` 或 `專案API現況.html`），**立刻停下提醒使用者先確認要提交至 `staging` 還是清除**，絕不擅自丟棄或漏推。
2. 同步最新遠端狀態：
   - `git fetch origin`
   - `git checkout staging && git pull origin staging`
   - `git checkout main && git pull origin main`
   - 切回 `staging` 進行健檢（確保檔案檢查對齊即將發布的 `staging` 最新版本）。
3. 檢查 `git log main..staging --oneline`：
   - 若無任何領先提交，直接回報「`staging` 與 `main` 目前內容完全一致，無須重複發布」並結束。
4. **發布前完整性健檢**（在 `staging` 上檢視本次 `main..staging` 涉及之 PRD 與開發包）：
   - **開發任務泳道狀態**：檢查涉及的 PRD 是否仍有開發包留在 `dev/pending/` 或 `dev/failed/`。
   - **CodeReview 核實狀態**：檢查所屬 PRD 的 `CodeReview.md` 是否已更新為 `✅ 實作核實版`。
   - **測試案例自測狀態**：若所屬 PRD 設有 `測試案例.md`，檢查是否已達 `✅ 100% 全量通過`（無殘留 `⬜ 待測`、`❌ 失敗`、`⏭️ 待後續包` 或未經確認之 `⚠️ 特殊備註略過`）。
   - **審查 HTML 狀態**：檢查所屬 PRD 是否已產出最新 `Review.html`（若無或已落後最新程式碼提交，主動提醒使用者）。
   - **決策審核紅線**：掃描涉及開發包的 `決策紀錄.md`，檢查是否仍有 `⏳ 未審核` 或 `擬由 D-xx 取代` 條目。
   - **全專案現況同步狀態（建議先於 `staging` 收齊）**：檢查所屬 PRD 的 `CodeReview.md` 是否已透過 `sync-docs` 同步至 `docs/api-state/專案API現況.md`（以及是否需要同步更新 `docs/api-state/專案API現況.html`），避免推完 `main` 後還需要額外再跑一次發布。
   - **異常處理鐵律**：若上述任一項存在缺漏、自測未全過、未審核決策、尚未產出 `Review.html` 或尚未同步 `專案API現況.md`，**必須立刻停下條列清單（附建議與原因）請使用者明確確認要先在 `staging` 補齊還是照常發布**，絕不默默放行！

### 步驟 2：合併 `staging` 進 `main` 並對齊雙分支
確認前置健檢全過（或已獲使用者明確點頭放行提醒項目）後執行：
1. 在 `main` 分支以 `--no-ff` 保留清晰發布里程碑：
   - `git checkout main`
   - `git merge --no-ff staging -m "release: 合併 staging 發布 <PRD編號或精簡摘要>"`
   - 若發生合併衝突：解完衝突後**必須重跑全專案 Build 與測試（如 `make check`）確認全數綠燈**才可完成合併提交。
2. 推送正式分支：
   - `git push origin main`
3. 將 `staging` 對齊最新 `main` 節點（避免下次發布時重複帶出舊提交，保持純單向乾淨水流）：
   - `git checkout staging`
   - `git merge --ff-only main`
   - `git push origin staging`

### 步驟 3：發布回報與溫馨提醒（嚴禁擅自推進下一步）
1. 清楚回報：
   - 本次發布上 `origin/main` 的 merge commit hash 與涵蓋之 PRD／開發任務包／文件同步清單
   - 確認 `main` 與 `staging` 已對齊同一節點且工作區維持在 `staging`（方便接下來繼續日常開發與文件討論）
2. **溫馨收尾（不擅自推進度）**：
   - 若本輪已於 `staging` 完成 `sync-docs` 與全專案現況 HTML 更新：清楚告知本輪 PRD 發布與現況同步皆已一次閉環收官，靜候使用者決定下一步。
   - 若使用者本次刻意先發布、延後同步 `專案API現況.md`：溫馨提醒日後可於 `staging` 手動觸發 `sync文件`（`sync-docs`）再單向發布即可。
