# 01：診所底座與帳號權限 — Code Review

- **所屬 PRD**：[01_診所底座與帳號權限](./01_診所底座與帳號權限.md)
- **核實狀態**：`📝 設計基準版（01_01 審查完成，待 coding-loop 實作核實）`
- **已收錄開發任務包**：`01_01`（設計基準完成；`01_02`、`01_03` 待後續審查補入）
- **最新更新日期**：2026-12-22
- **同步至 `docs/api-state/專案API現況.md` 狀態**：⏳ 尚未同步（待實作核實、審查 OK 且提測通過後由 `sync-docs` 手動同步）

---

## 0. 設計基準樹差異與文件／決策體檢（最高優先顯示）

- **相對設計基準樹有無改動**：尚待 `coding-loop` 實作核實
- **開發文件.md 是否於實作期異動**：尚未進入實作
- **決策紀錄.md 是否於實作期異動**：尚未進入實作
- **仍為 `⏳ 未審核` 之決策條目清單（`01_01`）**：
  - 本包 `01_01/D-01` ～ `01_01/D-24` 共 24 條決策**皆已為 `✅ 已審核`**（無未審核條目）。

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
- **操作位置**：首頁 `/` 系統就緒頁（`SystemStatusPage`）或 Docker Healthcheck／外部探測
- **預計真實入口**：`GET /api/v1/health`（`apps/api/src/medhub_api/modules/health/controllers/health_controller.py`）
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

- `01_01` 無業務資料表結構變更；僅建置 `Base.metadata` 統一約束命名規則（`ix`/`uq`/`ck`/`fk`/`pk`）與 Alembic 空白基線 `0001_init_baseline.py`（驗證升級流程並建立 `alembic_version` 表）`[01_01/D-13]`。

---

## 5. 閉環驗證摘要

- *（待 `coding-loop` 完成實作與閉環驗證後補填真實 Loop 次數、實跑指令結果與測試檔案清單）*
