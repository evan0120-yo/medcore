# MedHub

MedHub 是以真實上線標準打造的雲端醫療平台，從台灣單一診所的最小核心臨床閉環（**櫃檯掛號 → 護理初評 → 醫師看診／開單 → 護理執行 → 藥局審方／發藥**）出發，逐步演進至多診所 SaaS 與小醫院場域。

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

## 4. 專案關鍵文件導覽

| 文件 | 用途 |
|---|---|
| [PROJECT_PLAN.md](./PROJECT_PLAN.md) | 產品定位、四大 Phase 藍圖、大 Phase 1 小 Phase 切分與預留邊界清單 |
| [AGENTS.md](./AGENTS.md) | 協作原則、文件泳道結構與 8 大開發生命週期 Skills 分工 |
| [docs/api-state/專案API現況.md](./docs/api-state/專案API現況.md) | 全專案唯一持續迭代的已驗收最新 API 與業務邏輯現況（供 PM AI 與 Leader 現況 HTML，由 `sync-docs` 手動同步） |
| [docs/references/技術棧與環境規範.md](./docs/references/技術棧與環境規範.md) | 語言、框架、Monorepo 結構、全 Docker 啟動與提測環境規格 |
| [docs/references/CodingStyle規範.md](./docs/references/CodingStyle規範.md) | 程式碼風格、Boundary 四層架構、讀寫分離、UseCase 活流程圖與測試慣例 |
| [docs/references/決策審查與品質監控理念.md](./docs/references/決策審查與品質監控理念.md) | 決策紀錄、3 Block 記憶筆記、強制未審核與防 AI 幻覺／降智監控理念 |
| [docs/references/互動探索HTML製作規格.md](./docs/references/互動探索HTML製作規格.md) | 未來人工審查用互動探索 HTML（RD 變更審查版／Leader 專案現況版）產出規格 |