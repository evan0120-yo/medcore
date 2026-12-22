# 01：診所底座與帳號權限 — Code Review

- **所屬 PRD**：[01_診所底座與帳號權限](./01_診所底座與帳號權限.md)
- **核實狀態**：`✅ 實作核實版（01_01 已對照固定版本程式碼驗證；01_02、01_03 待後續審查補入）`
- **已收錄開發任務包**：`01_01`（✅ 實作核實完成；`01_02`、`01_03` 待後續審查補入）
- **最新更新日期**：2026-12-22
- **同步至 `docs/api-state/專案API現況.md` 狀態**：⏳ 尚未同步（待實作核實、審查 OK 且提測通過後由 `sync-docs` 手動同步）

---

## 0. 設計基準樹差異與文件／決策體檢（最高優先顯示）

- **相對設計基準樹有無改動**：`無改動（100% 依原定設計基準樹實作）`
- **開發文件.md 是否於實作期異動**：否
- **決策紀錄.md 是否於實作期異動**：否
- **仍為 `⏳ 未審核` 之決策條目清單（`01_01`）**：
  - 本範圍所有決策（`01_01/D-01` ～ `01_01/D-24` 共 24 條）皆為 `✅ 已審核`（無未審核條目）。

---

## 1. 總覽與業務分類清單

建立 MedHub 大 Phase 1 專案骨架、前後端共用底座、OpenAPI 契約同步與全 Docker 開發／提測雙環境（`01_01` 僅實作 1 支真實 API `GET /api/v1/health`；後續 `01_02`、`01_03` 新增之業務 API 將隨審查陸續補齊於本清單）。

### 系統底座 → 系統健康檢查與聯調
- `01｜GET /api/v1/health`｜系統健康檢查｜需求依據：`01_01 開發文件 §API #1`｜燈號：`🟢 新增`

---

## 2. 紅綠燈圖例

```text
🟢 新增：本次新增的檔案、方法、欄位、參數、資料表或邏輯
🟡 修改：既有東西仍存在，但簽章、責任或行為被改變
🔴 移除：本次 diff 中真的被刪除
⛔ 不再走：程式或舊路徑仍存在，但新流程不再使用
⚪ 沿用：本次沒有改，為了看懂完整路徑才顯示
⚠️ 發現：Code Review 找到的風險、矛盾、缺少依據或待留意行為
```

---

## 3. 各 API／主流程完整階層邏輯樹

### 01｜GET /api/v1/health — 系統健康檢查（🟢 新增）
- **操作位置**：首頁 `/` 系統就緒頁（`apps/web/src/features/system/pages/SystemStatusPage.tsx`）或 Docker Healthcheck／外部探測
- **真實入口**：`GET /api/v1/health`（`apps/api/src/medhub_api/modules/health/controllers/health_controller.py` → `get_health_query_use_case.py` → `health_query_service.py` → `health_repository.py`）
- **輸入／回傳摘要**：無請求參數；健康回 `200` + `HealthResponseDto`（`status: "ok"`），任一相依異常回 `503` + `HealthResponseDto`（`status: "degraded"`），JSON 皆為 `camelCase` 並附 `X-Trace-Id` Header。
- **快取／外部副作用**：唯讀探測 PostgreSQL 與 Redis，無寫入副作用。

```text
操作位置：首頁 / 系統就緒頁 [01_01/D-01] 或 Docker 探測
└─ 🟢 新增｜GET /api/v1/health（公開免登入、標準四層）[01_01/D-02]
   ├─ 🟢 新增｜取值：讀 X-Request-Id 或生成 req_<16hex> [共用: TraceIdMiddleware] [01_01/D-03]
   ├─ 🟢 新增｜取值：讀 APP_ENV 與 trace_id（GetHealthQueryUseCase）[01_01/D-02]
   ├─ 🟢 新增｜取值驗證：探測 DB(SELECT 1) 與 Redis(PING)，捕獲例外轉 down [01_01/D-04]
   └─ 🟢 新增｜彙總回傳 camelCase JSON＋X-Trace-Id [01_01/D-05][01_01/D-06]
      ├─ 🟢 新增｜全 up → 200（status: "ok"）[01_01/D-05]
      └─ 🟢 新增｜任一 down → 503（status: "degraded"）[01_01/D-05]
```

> 註：`01_01` 僅此 1 支真實 API；其餘無獨立 API 入口的純共用底座與架構選型決策（`01_01/D-07`～`D-24`：全域例外攔截、DB／Redis／EventBus、OpenAPI／前端底座／多語系、`import-linter`、Docker 雙環境、`Makefile`）皆集中收錄於 `01_01/決策紀錄.md`（全數 `✅ 已審核`），不另硬湊假 API 樹，待後續業務 API 樹觸及時直接掛接對應 `[01_01/D-xx]`。

---

## 4. Schema 變更樹

- `01_01` 無業務資料表結構變更；僅建置 `Base.metadata` 統一約束命名規則（`ix`/`uq`/`ck`/`fk`/`pk`）與 Alembic 空白基線 `apps/api/alembic/versions/0001_init_baseline.py`（已於真實 PostgreSQL 16 容器驗證 `alembic upgrade head` 並建立 `alembic_version` 表）`[01_01/D-13]`。

---

## 5. 閉環驗證摘要

- **`01_01`**：Loop `2/8` 通過（Loop 1 修正 Ruff import 排序、Pyright strict 型別標註、`import-linter` `allow_indirect_imports`、`Settings` 驗證轉拋 `ValueError` 與 Prettier 格式；Loop 2 全數綠燈）
  - **實跑指令與結果**：
    - `make check`（`check-contracts` 契約零漂移、`ruff check`、`ruff format --check`、`pyright` 0 errors、`lint-imports` 4 kept / 0 broken、`pytest` 9 passed、`eslint` 0 errors、`prettier --check`、`tsc --noEmit`、`vitest run` 5 passed、`vite build`）→ 全數通過
    - `pnpm --dir apps/web install --frozen-lockfile` → 通過
    - `docker compose config --quiet`、`docker compose -f deploy/docker-compose.test.yml config --quiet` → 通過
    - `APP_ENV=production bash deploy/scripts/reset-test-env.sh` → 成功以非零碼硬阻擋
    - 全端 Docker 提測環境 E2E（`docker compose -f deploy/docker-compose.test.yml up --build -d --wait` → `curl http://localhost:8001/api/v1/health` 200 OK → `curl http://localhost:5174/` 200 OK → `curl http://localhost:5174/api/v1/health` 代理 200 OK → `APP_ENV=test RESET_VIA_DOCKER=true bash deploy/scripts/reset-test-env.sh` 清空並重跑 `alembic upgrade head` 與 `seed_dev` → `down -v` 回收）→ 全數通過
  - **新增測試檔案清單**（全數標註「測試原因／保護點＋開發文件出處」）：
    - 後端（5 檔／9 測試）：
      - `apps/api/tests/integration/test_health_api.py`（2 測試）
      - `apps/api/tests/integration/test_exceptions_and_trace.py`（3 測試）
      - `apps/api/tests/unit/test_guardrails.py`（2 測試）
      - `apps/api/tests/unit/test_event_bus.py`（1 測試）
      - `apps/api/tests/unit/test_openapi_export.py`（1 測試）
    - 前端（4 檔／5 測試）：
      - `apps/web/src/locales/locales.test.ts`（1 測試）
      - `apps/web/src/components/layout/LocaleSwitcher.test.tsx`（1 測試）
      - `apps/web/src/lib/api/http-client.test.ts`（1 測試）
      - `apps/web/src/features/system/pages/SystemStatusPage.test.tsx`（2 測試）
