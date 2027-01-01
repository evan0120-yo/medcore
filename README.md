# MedHub

MedHub 是以真實上線標準打造的雲端醫療平台，目標涵蓋**台灣一般診所（含未來健保與自費情境）至多診所 SaaS 與小醫院場域**；專案從最小核心臨床閉環（**櫃檯掛號 → 護理初評 → 醫師看診／開單 → 護理執行 → 藥局審方／發藥**）起步，逐步擴展完整醫療生態。

> ⚠️ **重要產品前提（避免誤解）**：MedHub **不是**專為「純自費診所／醫院」打造的系統。大 Phase 1 之所以先以不含健保點數與收費批價的流程起步，純粹是開發分期策略（先聚焦跑通核心臨床閉環，降低前期健保申報規則門檻）；**健保申報、健保卡整合與收費批價皆為未來必定以獨立模組串接的核心功能**，所有前期模組與標準交換層（如 TW Core FHIR）皆須以此為前提保留擴充邊界。

> 📌 **目前專案階段**：專案藍圖、協作流程與技術環境規範建置中（尚未進入應用程式碼實作）。待小 Phase 1.1 底座任務完成後，即可依下方 Docker 指令一鍵啟動整套服務。

---

## 1. 技術棧總覽

- **專案結構**：單一 Repo Monorepo（前後端分離：`apps/api` Python、`apps/web` TypeScript、`contracts/openapi.json` 自動型別契約）
- **前端**：TypeScript（Strict）+ React 19 + Vite + Tailwind CSS v4 + shadcn/ui（Node.js v22 LTS + `pnpm`）
- **後端**：Python 3.12 + FastAPI + Pydantic v2 + SQLAlchemy 2.x（Async / `psycopg` v3）+ Alembic（`uv`）
- **資料庫與快取**：PostgreSQL + Redis（完全容器化啟動）
- **多語系**：預設支援 `en`、`zh-TW`、`zh-CN`，保留可擴充邊界
- 完整技術選型與演進考量請見：[docs/references/技術棧與環境規範.md](./docs/references/技術棧與環境規範.md)

---

## 2. 環境架構與全 Docker 化設計（含設計原因）

### 為什麼連 Database 與 Redis 都要全 Docker 化？
1. **一鍵即開即測**：不管是新成員、本地開發還是雲端沙盒，一條指令即可拉起 `db` + `redis` + `api` + `web` 並自動跑好 Migration 與示範資料，不需在本機手動安裝與設定 PostgreSQL 或 Redis。
2. **為「提測階段」讓 AI 放心操作**：未來大 Phase 1 完成後，會由 AI 直接操控 Web 介面跑完整臨床閉環測試。將資料庫與 Redis 完全關在 Docker 容器內隔離，測試階段就可以放心地把容器內 DB / Redis 的完整操作權限開放給 AI（塞測資、查表驗稽核紀錄、一鍵清空重測），完全不用擔心搞砸任何真實資料。

### 為什麼所有部署檔放 `deploy/`，根目錄還留一個 `compose.yml`？
本專案採用「**`deploy/` 集中管理 ＋ 根目錄薄入口**」設計：

```text
medhub/
├─ compose.yml                ← 根目錄極簡薄入口（僅 3 行 include，免背路徑）
├─ Makefile                   ← 統一全端 Lint、契約同步、Build 與測試入口
└─ deploy/                    ← 所有部署與容器檔集中放置處
   ├─ docker-compose.yml      ← 開發／一鍵全端啟動（db + redis + api + web + healthcheck）
   ├─ docker-compose.test.yml ← 提測／AI E2E 專用隔離環境（獨立 Port，可一鍵清空重建）
   ├─ api.Dockerfile          ← 後端多階段 Dockerfile（Python 3.12 + uv）
   ├─ web.Dockerfile          ← 前端 Dockerfile（Node 22 + pnpm）
   └─ scripts/                ← DB / Redis 重置、Seed 資料等輔助腳本
```

- **收進 `deploy/` 的原因**：把 Dockerfile、多套 Compose 檔與啟動腳本全部集中在單一資料夾，避免專案根目錄雜亂。
- **根目錄留 3 行 `compose.yml` 的原因**：Docker Compose 原生支援 `include: [deploy/docker-compose.yml]`。透過這層薄入口，任何人與 AI 在專案根目錄直接下標準的 `docker compose up` 就能一鍵啟動，不需要每次都記 `-f deploy/docker-compose.yml`。

---

## 3. 啟動與提測指令規劃（將於小 Phase 1.1 底座實作後生效）

### 一鍵啟動全端環境（前端 + 後端 + PostgreSQL + Redis）
```bash
docker compose up --build
```
- 啟動順序：`db`＋`redis`（通過 Healthcheck）→ `api`（自動執行 Alembic Migration ＋ 開發模式示範 Seed）→ `web`。
- 開發環境預設 Port：`web` (`5173`)、`api` (`8000`)、`db` (`5432`)、`redis` (`6379`)；示範角色帳號（櫃檯／護理／醫師／藥師）將於小 Phase 1.1 完成後補齊於此處。

### 停止並清空資料（回到乾淨初始狀態）
```bash
docker compose down -v
```

### 提測專用隔離環境（AI 自動化 Web / DB 驗證用）
```bash
docker compose -f deploy/docker-compose.test.yml up --build
```
- 使用獨立測試 Port（`5174` / `8001` / `5433` / `6380`）與獨立資料卷，開放測試期間完整 DB / Redis 操作與一鍵重置權限（正式環境 `APP_ENV=production` 嚴格硬阻擋所有重置與自動 Seed 功能）。

---

## 4. AI 協作開發流程與設計理念

MedHub 是一套針對**高頻 AI 輔助開發**所設計的工程協作體系，目標不只是「寫得快」，更要確保專案在高速推進後，開發者依然**完全掌握每一處技術決策**、能即時偵測 AI 品質異常，並讓 **RD、PM 與 Leader** 各自拿到最適合閱讀的單一真相資訊。

### 4.1 端到端開發與知識產出流程

```text
1. PRD 定案（純 PM 業務視角：`draft/` → `qa-draft/`）
   └─ 大 Phase 1 依產品交付切出核心 PRD，一份 PRD 對應一份對外交付單位
        ↓
2. QA 測試案例定案（`qa-test-workflow`：`qa-draft/` → `done/`）
   └─ 以 QA 找碴視角將 PRD 展開為逐條可操作打勾的 `測試案例.md`（P0 冒煙／P1 核心／P2 例外），雙定案後移入 `done/` 並建 `dev/`
        ↓
3. 開發文件 ＋ 決策紀錄（工程拆包，如 02_01 / 02_02）
   ├─ 開發文件.md：架構、Schema、API 契約、流程、可執行驗收指令，以及置頂「開發與自測追蹤清單」狀態欄
   ├─ 決策紀錄.md：3 Block 記憶筆記（核心結論 / 討論脈絡 / 備註），預設 ⏳ 未審核
   └─ 同步於 PRD 的 `測試案例.md` 標記各條 `歸屬包`
        ↓
4. 開發前看樹逐點審查（按 API 與共用主流程分批）
   ├─ 先呈現完整 Code Review 設計基準邏輯樹，再順樹逐點確認原因與 Block 1 說法
   └─ 確認後即時建立／更新 PRD 級 CodeReview.md（📝 設計基準版）並將決策翻為 ✅ 已審核 → 放入 pending 池
        ↓
5. coding-loop 單包雙層閉環實作與真實畫面自測（功能分支 `feat/<任務鍵>`）
   ├─ 內圈工程閉環（上限 8 次）：同時對照開發文件、決策紀錄與設計基準樹，完成 Build／Lint／單元整合測試／CodingStyle
   ├─ 外圈強制真實畫面自測（上限 5 輪）：真實啟動服務＋Playwright 真瀏覽器逐條跑完 `測試案例.md`（本包＋前包累計全量）
   │  └─ 有失敗先完整蒐集 → 回寫 `開發文件.md` 狀態欄 → 修正重跑內圈 → 全部重測（含原本通過項）直到 100% 全綠
   └─ 通過後將 CodeReview.md 升級為 ✅ 實作核實版並於視窗完整顯示（含設計基準樹差異與自測打勾摘要）
      → 停在功能分支 `feat/<任務鍵>` 保留未提交變更等開發者掃碼驗收，確認點頭後才提交、合併回 `staging` 並推送 `origin/staging`
        ↓
6. 提測前審查（`staging`）：RD 變更審查版互動探索 HTML（`Review.html`）
   └─ 檢驗 PRD 的 CodeReview.md（實作核實版）OK 即直接 Copy 沿用（零重工）
      補上關鍵程式句、IDE 原碼視窗與單份合併 3-Block 決策筆記，作為防降智照妖鏡與個人速查 Note
        ↓
7. 審查確認 OK（`staging`）：手動觸發「sync文件（`sync-docs`）」＋更新全專案現況 HTML
   ├─ 健檢實作核實狀態、缺漏、未審核決策與合併衝突（有疑慮必先發問，絕不硬蓋）
   └─ 檢驗 OK 直接 Copy 沿用並拔掉紅綠燈，合併至全專案唯一 docs/api-state/專案API現況.md
        ├─► PM 與 PM 的 AI：無紅綠燈、無程式碼雜訊，輔助精準開立新需求
        └─► 全專案現況版互動探索 HTML（`專案API現況.html`）：直接沿用呈現全專案最新全貌
        ↓
8. 正式發布（`staging → main`）：手動觸發 `release-main`
   └─ 前置健檢（含 `測試案例.md` 100% 通過）全過後，單向 `--no-ff` 合併 `staging` 進 `main` 並對齊雙分支
```

### 4.2 為什麼這樣設計？（四大核心考量）

1. **高速開發下的個人記憶筆記（External Note）**
   - 當 AI 協作流程跑順、開發速度大幅提升後，即使開發者全程參與每個設計決策，事後仍很難單靠人腦記住每一處細節取捨。
   - 若面對同事、主管或合作方提問時只能回答「我先查一下再問 AI」，對外容易產生未掌握系統的疑慮。透過 3 Block `決策紀錄.md`（**Block 1 核心結論**、**Block 2 討論脈絡記憶鉤子**、**Block 3 額外備註**）對接提測前的互動探索 HTML，打開就能秒速回溯當時的判斷依據。

2. **全面透明與防 AI 幻覺／模型降智的「照妖鏡」**
   - 不只開發者主動拍板的架構，凡是 AI 在起草或實作期間自行補做的技術決定，都必須強制寫入 `決策紀錄.md` 並預設標記為 `⏳ 未審核`，攤開接受審核。
   - 開發前即先產出並審過 `CodeReview.md` 設計基準樹；開發期間保留合理微調細節的彈性以維持速度（但不可偷降驗收標準或覆寫已審核舊原文），並在 `coding-loop` 完成時**再次顯示邏輯樹並強制交代「相對設計基準樹有無改動、改哪裡、原因是什麼」與未審核清單**（搭配人工檢視 Git Diff）。一旦出現未交代的樹節點偏離、未經審核的決策或無依據的增刪改，即可立刻察覺 AI 幻覺升高或模型品質波動／降智，即時調整止血。

3. **單一顆粒度標準與「一次生成、下游零重工」**
   - 全專案由 `.agents/skills/code-review/SKILL.md` 統一掌管邏輯樹顆粒度、中文動作 Header（`取值：`／`驗證：`／`取值驗證：`）與紅綠燈語意，並以結果論將決策顆粒度直接綁定其上（所有增刪改節點皆須有據可查）。
   - 邏輯樹在設計審查期就依統一標準生成一次（`📝 設計基準版`），`coding-loop` 核實無偏離就直接沿用升級為 `✅ 實作核實版`；後續的 RD 變更審查 HTML 與 `sync文件` 一律採「**先檢驗 OK → 直接 Copy 沿用**」，杜絕重複思考生成造成的 token 浪費與語意漂移。

4. **按角色與視角分流資訊（RD / PM / Leader 各取所需）**
   - **產品與工程解耦**：子開發包（如 `01_01`、`01_02`）僅為工程實作切分；變更審查文件 `CodeReview.md` 一律按 **PRD** 彙整（一份 PRD 一份），貼合真實產品交付粒度。
   - **現況與變更分離**：尚未確認的開發改動絕不自動污染全專案現況，必待於 `staging` 審查確認 OK 後手動觸發 `sync文件` 同步至 `docs/api-state/專案API現況.md`，拔除紅綠燈與底層程式碼雜訊，讓 PM 的 AI 與 Leader 現況 HTML 直接取得最乾淨、最準確的系統現行全貌，最終再由 `release-main` 單向發布至 `main`。

> 完整運作細節、3 Block 格式鐵律與 11 個專案級 Skills 分工請見：[決策審查與品質監控理念.md](./docs/references/決策審查與品質監控理念.md) 與 [AGENTS.md](./AGENTS.md)。

---

## 5. 專案關鍵文件導覽

| 文件 | 用途 |
|---|---|
| [PROJECT_PLAN.md](./PROJECT_PLAN.md) | 產品定位、四大 Phase 藍圖、大 Phase 1 小 Phase 切分與預留邊界清單 |
| [docs/references/臨床設計哲學與責任邊界.md](./docs/references/臨床設計哲學與責任邊界.md) | 真實醫療現場現況、院方高權限後台控制權設計初衷與權責界線說明 |
| [AGENTS.md](./AGENTS.md) | 協作原則、文件泳道結構與開發生命週期 Skills 分工 |
| [docs/api-state/專案API現況.md](./docs/api-state/專案API現況.md) | 全專案唯一持續迭代的已驗收最新 API 與業務邏輯現況（供 PM AI 與 Leader 現況 HTML，由 `sync-docs` 手動同步） |
| [docs/references/技術棧與環境規範.md](./docs/references/技術棧與環境規範.md) | 語言、框架、Monorepo 結構、全 Docker 啟動與提測環境規格 |
| [docs/references/CodingStyle規範.md](./docs/references/CodingStyle規範.md) | 程式碼風格、Boundary 四層架構、讀寫分離、UseCase 活流程圖與測試慣例 |
| [docs/references/決策審查與品質監控理念.md](./docs/references/決策審查與品質監控理念.md) | 決策紀錄、3 Block 記憶筆記、強制未審核與防 AI 幻覺／降智監控理念 |
| [docs/references/互動探索HTML概念與原則.md](./docs/references/互動探索HTML概念與原則.md) | 互動探索 HTML（單一 PRD 變更審查版／全專案現況版）設計哲學、雙版本分工與驗收原則 |
| [docs/references/互動探索HTML詳細設計.md](./docs/references/互動探索HTML詳細設計.md) | 互動探索 HTML 整頁區塊骨架、導覽層級、右側多分頁抽屜、IDE 區塊高亮與視覺元件詳細設計 |