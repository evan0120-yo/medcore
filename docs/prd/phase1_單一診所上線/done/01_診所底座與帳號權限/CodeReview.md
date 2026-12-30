# 01：診所底座與帳號權限 — Code Review

- **所屬 PRD**：[01_診所底座與帳號權限](./01_診所底座與帳號權限.md)
- **核實狀態**：`✅ 實作核實版（已對照固定版本程式碼驗證；01_01、01_02、01_03 全數實作核實並已合併歸檔）`
- **已收錄開發任務包**：`01_01`（✅ 實作核實並已歸檔 `dev/done/`）、`01_02`（✅ 實作核實並已歸檔 `dev/done/`）、`01_03`（✅ 實作核實並已歸檔 `dev/done/`）
- **最新更新日期**：2026-12-30（對齊 `staging @ 50f4ff3` 呼叫分層連續覆蓋與 `⚠️ 缺少依據` 體檢，與 `Review.html` 100% 同步）
- **同步至 `docs/api-state/專案API現況.md` 狀態**：⏳ 尚未同步（待整份 PRD 提測通過後由 `sync-docs` 手動同步）

---

## 0. 設計基準樹差異與文件／決策體檢（最高優先顯示）

- **`01_01`（✅ 已實作核實並合併歸檔）**：
  - **相對設計基準樹有無改動**：`無改動（100% 依原定設計基準樹實作）`
  - **開發文件.md / 決策紀錄.md 是否於實作期異動**：否
  - **未審核決策**：無（`01_01/D-01` ～ `01_01/D-24` 共 24 條皆為 `✅ 已審核`）
- **`01_02`（✅ 已實作核實並合併歸檔）**：
  - **相對設計基準樹有無改動**：`微幅結構入口對齊（1 處，業務行為零變更）`
    - **API `10｜POST /api/v1/platform/auth/login`**：建立平台 Session 步驟原設計基準樹標示 `[共用: SessionCommandService]` → 實作對齊 `開發文件.md` 跨 Boundary 寫入鐵律（§架構與模組設計 #2）與 `import-linter` 硬契約（禁止 `platform` 直接匯入 `auth.services.commands`），改經薄封裝 `[共用: CreateSessionUseCase]` 轉呼 `SessionCommandService`，業務邏輯、Redis Key 與回傳契約 100% 一致。其餘 12 支 API 與 Migration `0002` Schema 變更樹皆 100% 依設計基準樹原樣實作。
  - **開發文件.md / 決策紀錄.md 是否於實作期異動**：否（零異動）
  - **未審核決策**：無（`01_02/D-01` ～ `01_02/D-31` 共 **31/31 條皆為 `✅ 已審核`**）
- **`01_03`（✅ 已實作核實並合併歸檔）**：
  - **相對設計基準樹有無改動**：`微幅併發上鎖時機加嚴對齊（1 處，業務行為與 API 契約零變更）`
    - **API `25｜PATCH /api/v1/staff/{userId}`、`26｜POST /api/v1/staff/{userId}/deactivate`、`30｜DELETE /api/v1/staff/{userId}/badge`**：
      - **原設計基準樹**：`開啟交易查本診所目標帳號；若涉及 CLINIC_OWNER（或 4 項核心管理權），首句呼叫 LockClinicUseCase（SELECT clinics FOR UPDATE）`
      - **實際實作**：`開啟交易第一句即無條件呼叫 LockClinicUseCase（SELECT clinics FOR UPDATE）取得診所排他行鎖並讀取最新登入政策，再讀取目標帳號與角色執行後續檢核`
      - **原因與依據**：嚴格對齊 `01_03/D-06` Block 3（PostgreSQL `READ COMMITTED` 下必須在讀取任何狀態前即先行鎖定 `clinics`，杜絕先讀出非負責人再上鎖前夕被另一併發交易升格為負責人或切換僅員工卡模式的 TOCTOU 競態窗口）；對單診所管理寫入效能影響可忽略，安全性更嚴謹。
    - 其餘全部項目（API `03`/`04`/`05`/`08` Hybrid RBAC 連動與個人擴充欄位、新增 API `15`～`24`、`27`～`29`、以及 Migration `0003` Schema 變更樹）皆 **100% 依原定設計基準樹實作**；另為維持 `import-linter` 24/24 零循環依賴，於 `modules/auth/` 抽出零跨模組依賴之 `session_dependencies.py` 與 `ClinicPolicySnapshotDto` 作為模組內部 DI／DTO 邊界（不影響任何邏輯樹步驟與 API 契約）。
  - **開發文件.md 是否於實作期異動**：否（零異動）
  - **決策紀錄.md 是否於實作期異動**：否（零異動）
  - **未審核決策**：無（`01_03/D-01` ～ `01_03/D-15` 共 **15/15 條皆為 `✅ 已審核`**；整份 PRD `01` 累計 70/70 條決策全數已審核）
- **⚠️ 實作核實「缺少依據」透明體檢（2026-12-30 全量逐行覆蓋盤點，共 5 大類 35 處／涵蓋 19 支 API，待後續補討論寫入決策紀錄）**：
  1. **登入端點擷取來源 IP（`request.client.host`）與 `User-Agent`**（API `03`、`04`、`10`，共 3 處）：未討論記錄 IP／UA 與反向代理 `X-Forwarded-For` 信任邊界。
  2. **改密輪換 Session 時 `auth_method` 解析失敗靜默降級為 `PASSWORD`**（API `08`，共 1 處）：未討論解析異常處置與 E6 救援改密後是否清除 `used_rescue_channel`。
  3. **UseCase 層重複防衛性檢查 `auth_context.clinic_id is None → 403`**（API `15`～`20`、`22`～`30`，共 15 處）：未討論應於 Guard 層輸出收窄型別 `ClinicAuthContext` 或各 UseCase 重複攔截。
  4. **查無本診所／跨診所／PLATFORM 目標 ID 時統一回 `404 RESOURCE_NOT_FOUND`**（API `15`、`16`、`20`、`23`～`30`，共 11 處）：未明文決定隱藏存在性統一回 `404`（而非 `403`）。
  5. **員工狀態機嚴格 `400` 阻擋（`STAFF_ALREADY_INACTIVE`、`STAFF_ALREADY_ACTIVE`、`STAFF_INACTIVE`、`BADGE_NOT_BOUND`）**（API `26`～`30`，共 5 處）：僅列於 `01_03/開發文件.md`，未於 PRD 01 或決策紀錄討論嚴格 `400` 與冪等／允許預操作取捨。

---

## 1. 總覽與業務分類清單

建立 MedHub 大 Phase 1 專案骨架、前後端共用底座、OpenAPI 契約同步、全 Docker 雙環境（`01_01` 已完成）、診所雙軌認證、語意化權限、平台開通救援與安全稽核（`01_02` 已完成），以及診所基本資料、欄位規則、高權限政策、Hybrid RBAC 權限微調與員工卡片管理（`01_03` 已全量實作核實並合併歸檔，整份 PRD `01` 開發全數完成）。

### 系統底座 → 系統健康檢查與聯調
- `01｜GET /api/v1/health`｜系統健康檢查｜需求依據：`01_01 開發文件 §API #1`｜燈號：`🟢 新增`（✅ `01_01` 實作核實）

### 身分認證 → 診所雙軌登入（✅ `01_02`、`01_03` 實作核實）
- `02｜GET /api/v1/auth/login-options`｜取得診所登入選項與預設語系｜需求依據：`01_02 開發文件 §API #1`｜燈號：`🟢 新增`
- `03｜POST /api/v1/auth/login/password`｜診所帳號密碼登入（含 E6 救援通道；`01_03` 同步套用個人權限覆寫與個人擴充欄）｜需求依據：`01_02 開發文件 §API #2`、`01_03 開發文件 §既有 API 擴充`｜燈號：`🟢 新增`
- `04｜POST /api/v1/auth/login/badge`｜診所員工卡純刷卡登入（`01_03` 同步套用個人權限覆寫與個人擴充欄）｜需求依據：`01_02 開發文件 §API #3`、`01_03 開發文件 §既有 API 擴充`｜燈號：`🟢 新增`

### 身分認證 → 認證守門、個人資訊與多裝置登出（✅ `01_02`、`01_03` 實作核實）
- `05｜GET /api/v1/auth/me`｜取得目前登入者資訊與權限上下文（含共用認證守門、`01_03` 升級個人權限覆寫 0 秒生效與個人基本擴充欄）｜需求依據：`01_02 開發文件 §API #6`、`01_03 開發文件 §既有 API 擴充`｜燈號：`🟢 新增`
- `06｜POST /api/v1/auth/logout`｜單裝置登出｜需求依據：`01_02 開發文件 §API #4`｜燈號：`🟢 新增`
- `07｜POST /api/v1/auth/logout-all`｜一鍵登出全部裝置｜需求依據：`01_02 開發文件 §API #5`｜燈號：`🟢 新增`

### 個人設定 → 密碼變更與介面語系偏好（✅ `01_02`、`01_03` 實作核實）
- `08｜POST /api/v1/me/change-password`｜自行／首登強制改密（含 Session 輪換；`01_03` 同步套用個人權限覆寫與個人擴充欄）｜需求依據：`01_02 開發文件 §API #7`、`01_03 開發文件 §既有 API 擴充`｜燈號：`🟢 新增`
- `09｜PATCH /api/v1/me/locale`｜更新個人介面語系偏好｜需求依據：`01_02 開發文件 §API #8`｜燈號：`🟢 新增`

### 平台管理員專區 → 獨立登入、開通與 E6 緊急救援（✅ `01_02` 實作核實）
- `10｜POST /api/v1/platform/auth/login`｜平台管理員獨立登入｜需求依據：`01_02 開發文件 §API #9`｜燈號：`🟢 新增`
- `11｜GET /api/v1/platform/clinic-owners`｜查詢診所負責人清單與登入模式摘要｜需求依據：`01_02 開發文件 §API #10`｜燈號：`🟢 新增`
- `12｜POST /api/v1/platform/clinic-owners`｜建立診所負責人與一次性臨時密碼｜需求依據：`01_02 開發文件 §API #11`｜燈號：`🟢 新增`
- `13｜POST /api/v1/platform/clinic-owners/{userId}/rescue`｜E6 緊急救援診所負責人｜需求依據：`01_02 開發文件 §API #12`｜燈號：`🟢 新增`

### 安全稽核 → 唯讀分級查詢（✅ `01_02`、`01_03` 實作核實）
- `14｜GET /api/v1/audit-logs`｜唯讀查詢安全稽核紀錄（依角色分級過濾；`01_03` 擴充 13 種診所／欄位／員工／權限／卡片事件並將 `CLINIC_FIELD_SETTINGS_UPDATED` 納入僅負責人可見）｜需求依據：`01_02 開發文件 §API #13`、`01_03 開發文件 §安全稽核擴充`｜燈號：`🟢 新增`

### 診所設定 → 診所基本資料與表單欄位規則（✅ `01_03` 實作核實）
- `15｜GET /api/v1/clinic/profile`｜取得診所基本資料與診所端欄位規則｜需求依據：`01_03 開發文件 §API #1`｜燈號：`🟢 新增`
- `16｜PATCH /api/v1/clinic/profile`｜更新診所基本資料（含診所預設語系）｜需求依據：`01_03 開發文件 §API #2`｜燈號：`🟢 新增`
- `17｜GET /api/v1/clinic/field-settings`｜取得後台表單欄位顯示／必填規則｜需求依據：`01_03 開發文件 §API #3`｜燈號：`🟢 新增`
- `18｜PUT /api/v1/clinic/field-settings`｜整批更新預置擴充欄位顯示／必填規則｜需求依據：`01_03 開發文件 §API #4`｜燈號：`🟢 新增`

### 診所設定 → 高權限政策開關區（✅ `01_03` 實作核實）
- `19｜GET /api/v1/clinic/policies`｜取得高權限政策開關與防鎖死安全指標｜需求依據：`01_03 開發文件 §API #5`｜燈號：`🟢 新增`
- `20｜PATCH /api/v1/clinic/policies`｜更新高權限政策開關（E3/E4 防鎖死＋FOR UPDATE 併發鎖）｜需求依據：`01_03 開發文件 §API #6`｜燈號：`🟢 新增`

### 員工與權限管理 → Hybrid RBAC 目錄與員工查詢（✅ `01_03` 實作核實）
- `21｜GET /api/v1/staff/permission-catalog`｜取得 Hybrid RBAC 24 項權限目錄與角色預設映射｜需求依據：`01_03 開發文件 §API #7`｜燈號：`🟢 新增`
- `22｜GET /api/v1/staff`｜分頁搜尋本診所員工清單（含 E2 唯讀保護標示）｜需求依據：`01_03 開發文件 §API #8`｜燈號：`🟢 新增`
- `23｜GET /api/v1/staff/{userId}`｜取得單一員工完整詳情（含覆寫與生效權限）｜需求依據：`01_03 開發文件 §API #9`｜燈號：`🟢 新增`

### 員工與權限管理 → 員工建檔與編輯（✅ `01_03` 實作核實）
- `24｜POST /api/v1/staff`｜建立員工帳號（動態欄位＋選配現場綁卡＋Hybrid RBAC 覆寫）｜需求依據：`01_03 開發文件 §API #10`｜燈號：`🟢 新增`
- `25｜PATCH /api/v1/staff/{userId}`｜編輯員工資料、角色與個人權限覆寫（E1/E2/E5/防自鎖＋FOR UPDATE）｜需求依據：`01_03 開發文件 §API #11`｜燈號：`🟢 新增`

### 員工與權限管理 → 帳號停用復用、重設密碼與員工卡管理（✅ `01_03` 實作核實）
- `26｜POST /api/v1/staff/{userId}/deactivate`｜停用員工帳號（禁硬刪＋清空綁卡＋0 秒撤銷全裝置 Session）｜需求依據：`01_03 開發文件 §API #12`｜燈號：`🟢 新增`
- `27｜POST /api/v1/staff/{userId}/reactivate`｜重新啟用已停用帳號（維持未綁卡須重綁）｜需求依據：`01_03 開發文件 §API #13`｜燈號：`🟢 新增`
- `28｜POST /api/v1/staff/{userId}/reset-password`｜重設員工一次性臨時密碼（不限登入模式＋同步撤銷舊 Session）｜需求依據：`01_03 開發文件 §API #14`｜燈號：`🟢 新增`
- `29｜PUT /api/v1/staff/{userId}/badge`｜綁定或換綁員工卡（單一原子覆蓋，滿足 E5/E7/E8）｜需求依據：`01_03 開發文件 §API #15`｜燈號：`🟢 新增`
- `30｜DELETE /api/v1/staff/{userId}/badge`｜掛失／解除員工卡綁定（立即清空可回收＋E5 防鎖死）｜需求依據：`01_03 開發文件 §API #16`｜燈號：`🟢 新增`

---

## 2. 紅綠燈圖例

```text
🟢 新增：本次新增的檔案、方法、欄位、參數、資料表或邏輯
🟡 修改：既有東西仍存在，但簽章、責任或行為被改變
🔴 移除：本次 diff 中真的被刪除
⛔ 不再走：程式或舊路徑仍存在，但新流程不再使用
⚪ 沿用：僅限「修改既有 API」時，標示這支 API 原本就有、本次未改的步驟（全新 API 不出現 ⚪ 沿用）
🟣 複用：呼叫複用既有共用元件／方法（Middleware、Guard、共用 Service/UseCase）；若本次同時修改該共用元件，主節點維持 🟣 複用，下方拉子分支標 🟡 修改／🟢 新增 說明改動
⚠️ 發現：Code Review 找到的風險、矛盾、缺少依據或待留意行為
```

---

## 3. 各 API／主流程完整階層邏輯樹

> 嚴格遵守 `code-review` Skill 呼叫堆疊連續性（`1 Middleware/Guard/Controller → 2 單一主 UseCase → 3 緊貼呼叫點之 Domain Service`，不展開 Repository）與無跳行區塊覆蓋，全 30 支 API 合計 **313 個執行節點**（其中 **35 處**誠實標示 `⚠️ 缺少依據`），與 `Review.html` 100% 同步。

### 01｜GET /api/v1/health — 系統健康檢查（🟢 新增｜✅ `01_01` 實作核實）
- **操作位置**：首頁 `/`（`01_02` 起移至 `/system-status`）系統就緒頁（`apps/web/src/features/system/pages/SystemStatusPage.tsx`）或 Docker Healthcheck／外部探測
- **真實入口**：`GET /api/v1/health`（`apps/api/src/medhub_api/modules/health/controllers/health_controller.py` → `get_health_query_use_case.py` → `health_query_service.py` → `health_repository.py`）
- **輸入／回傳摘要**：無請求參數；健康回 `200` + `HealthResponseDto`（`status: "ok"`），任一相依異常回 `503` + `HealthResponseDto`（`status: "degraded"`），JSON 皆為 `camelCase` 並附 `X-Trace-Id` Header。
- **快取／外部副作用**：唯讀探測 PostgreSQL 與 Redis，無寫入副作用。
- **統計與依據**：執行節點 `7` 個｜✅ 全數有依據且已審核

```text
操作位置：首頁 / 系統就緒頁 或 Docker 探測 [01_01/D-01]
├─ 🟣 複用｜[Middleware] 取值：讀取或生成請求 Trace ID 並寫入回應 X-Trace-Id (trace_id.py:L48–66) [共用: TraceIdMiddleware] [01_01/D-03]
├─ 🟢 新增｜[Controller] GET /api/v1/health（公開免登入、標準四層；轉交 GetHealthQueryUseCase） (health_controller.py:L26–31) [01_01/D-02]
│  ├─ 🟢 新增｜[UseCase] 取值：讀取目前 APP_ENV 與請求 trace_id (get_health_query_use_case.py:L24–25) [01_01/D-02][01_01/D-03]
│  ├─ 🟢 新增｜[UseCase] 取值驗證：呼叫 HealthQueryService 探測 PostgreSQL 與 Redis 相依連線 (get_health_query_use_case.py:L28) [01_01/D-04]
│  │  └─ 🟢 新增｜[Service] 取值驗證：依序探測 PostgreSQL(SELECT 1) 與 Redis(PING)，異常轉 down 並組裝 HealthServicesDto (health_query_service.py:L13–15) [01_01/D-04]
│  └─ 🟢 新增｜[UseCase] 彙總整體健康狀態（全 up → ok；任一 down → degraded）並回傳 HealthResponseDto (get_health_query_use_case.py:L31–42) [01_01/D-05][01_01/D-06]
└─ 🟢 新增｜[Controller] 依結果設定 HTTP 狀態碼（ok → 200；degraded → 503）並回傳 camelCase JSON＋X-Trace-Id (health_controller.py:L32–37) [01_01/D-05][01_01/D-06]
```

### 02｜GET /api/v1/auth/login-options — 取得診所登入選項與預設語系（🟢 新增｜✅ `01_02` 實作核實）
- **操作位置**：診所登入頁 `/login`（`apps/web/src/features/auth/pages/LoginPage.tsx`）載入時
- **真實入口**：`GET /api/v1/auth/login-options`（`modules/auth/controllers/auth_controller.py` → `get_login_options_query_use_case.py` → `ClinicQueryService`）
- **輸入／回傳摘要**：無請求參數；回傳 `200` + `LoginOptionsResponseDto`（`clinicId`、`clinicName`、`defaultLocale`、`allowPasswordLogin`、`allowBadgeLogin`）。
- **快取／外部副作用**：唯讀查詢單診所公開設定，無寫入副作用。
- **統計與依據**：執行節點 `4` 個｜✅ 全數有依據且已審核

```text
操作位置：診所登入頁 /login 載入 [01_02/D-10]
├─ 🟣 複用｜[Middleware] 取值：讀取或生成請求 Trace ID 並寫入回應 X-Trace-Id (trace_id.py:L48–66) [共用: TraceIdMiddleware] [01_01/D-03]
└─ 🟢 新增｜[Controller] GET /api/v1/auth/login-options（公開免登入，轉交 GetLoginOptionsQueryUseCase） (auth_controller.py:L59–62) [01_02/D-10]
   ├─ 🟢 新增｜[UseCase] 取值：查詢預設單診所公開顯示名稱、預設語系與雙軌登入政策開關（ClinicQueryService） (get_login_options_query_use_case.py:L13) [01_02/D-10][01_02/D-19]
   └─ 🟢 新增｜[UseCase] 回傳 200 LoginOptionsResponseDto（camelCase） (get_login_options_query_use_case.py:L16–22) [01_02/D-10][01_01/D-06]
```

### 03｜POST /api/v1/auth/login/password — 診所帳號密碼登入（🟢 新增｜✅ `01_02` 實作核實）
- **操作位置**：診所登入頁 `/login`（帳密頁籤，或僅卡模式下之折疊 E6 救援入口）
- **真實入口**：`POST /api/v1/auth/login/password`（`modules/auth/controllers/auth_controller.py` → `login_with_password_use_case.py` → `ClinicQueryService` / `StaffQueryService` / `SessionCommandService` / `WriteAuditLogUseCase`）
- **輸入／回傳摘要**：`{ email, password }`；成功回 `200` + `CurrentUserResponseDto` 並設 `HttpOnly` `medhub_session` Cookie；關閉帳密且非救援回 `403 PASSWORD_LOGIN_DISABLED`；帳號不存在／停用／未設密／密錯統一回 `401 INVALID_CREDENTIALS`。
- **快取／外部副作用**：寫入 Redis Session 與 `user_sessions` 集合，並寫入 PostgreSQL `audit_logs`（成功或失敗）。
- **統計與依據**：執行節點 `11` 個｜⚠️ 缺少依據 1 處

```text
操作位置：診所登入頁 /login 帳密送出
├─ 🟣 複用｜[Middleware] 取值：讀取或生成請求 Trace ID 並寫入回應 X-Trace-Id (trace_id.py:L48–66) [共用: TraceIdMiddleware] [01_01/D-03]
├─ 🟣 複用｜[Middleware] 驗證：CSRF 自訂 Header（X-Requested-With: MedHub，缺漏回 403） (csrf_header.py:L37–55) [共用: CsrfHeaderMiddleware] [01_02/D-04]
├─ 🟢 新增｜[Controller] POST /api/v1/auth/login/password（公開、診所層專用） (auth_controller.py:L70–76) [PRD 01 §4.3]
├─ 🟢 新增｜[Controller] 取值：從 Request 擷取來源 IP（request.client.host）與 User-Agent 傳入登入命令 (auth_controller.py:L77–85) ⚠️ 缺少依據
│  ├─ 🟢 新增｜[UseCase] 取值：將 Email 去空白轉小寫正規化，查預設診所登入政策（ClinicQueryService）與診所帳號（StaffQueryService） (login_with_password_use_case.py:L71–78) [01_02/D-19]
│  ├─ 🟢 新增｜[UseCase] 驗證：驗證是否允許帳密登入：開啟則通過；關閉則僅放行 24h E6 救援窗內有效 CLINIC_OWNER（否則記 LOGIN_FAILED → 403 PASSWORD_LOGIN_DISABLED） (login_with_password_use_case.py:L81–98) [01_02/D-15][01_02/D-11] [PRD 01 §4.3][PRD 01 E6]
│  ├─ 🟣 複用｜[UseCase] 驗證：驗證帳號存在、啟用(E11)、已設密(E9)且 Argon2id 密碼相符（任一不符記 LOGIN_FAILED 且絕不記明文 → 401 INVALID_CREDENTIALS） (login_with_password_use_case.py:L101–115) [共用: PasswordHasher] [01_02/D-02][01_02/D-11] [PRD 01 §4.3][PRD 01 E9][PRD 01 E11]
│  ├─ 🟣 複用｜[UseCase] 建立全新 Redis Opaque Session 並註冊至 user_sessions 裝置集合 (login_with_password_use_case.py:L118–124) [共用: SessionCommandService] [01_02/D-03]
│  ├─ 🟣 複用｜[UseCase] 寫入 LOGIN_SUCCEEDED 稽核（authMethod=PASSWORD, usedRescueChannel） (login_with_password_use_case.py:L127–147) [共用: WriteAuditLogUseCase] [01_02/D-03] [PRD 01 §4.6]
│  └─ 🟢 新增｜[UseCase] 解析即時 Hybrid RBAC 權限並組裝 CurrentUserResponseDto 及新 session_id 回傳 Controller (login_with_password_use_case.py:L150–169) [01_03/D-07][01_03/D-01]
└─ 🟢 新增｜[Controller] 寫入 HttpOnly/SameSite=Lax medhub_session Cookie 並回傳 200 CurrentUserResponseDto（camelCase） (auth_controller.py:L86–87) [01_02/D-03][01_01/D-06]
```

### 04｜POST /api/v1/auth/login/badge — 診所員工卡純刷卡登入（🟢 新增｜✅ `01_02` 實作核實）
- **操作位置**：診所登入頁 `/login`（員工卡純刷卡面板，USB 刷卡機掃入 Enter 即送出）
- **真實入口**：`POST /api/v1/auth/login/badge`（`modules/auth/controllers/auth_controller.py` → `login_with_badge_use_case.py` → `ClinicQueryService` / `StaffQueryService.verify_badge_credential` / `SessionCommandService` / `WriteAuditLogUseCase`）
- **輸入／回傳摘要**：`{ badgeCode }`；成功回 `200` + `CurrentUserResponseDto` 並設 `HttpOnly` Cookie；關閉刷卡回 `403 BADGE_LOGIN_DISABLED`；查無有效綁定卡或已停用回 `401 INVALID_BADGE_CREDENTIAL`。
- **快取／外部副作用**：寫入 Redis Session 與 `user_sessions` 集合，並寫入 PostgreSQL `audit_logs`（失敗僅記末 4 碼 `displayHint`，絕不記原卡號）。
- **統計與依據**：執行節點 `11` 個｜⚠️ 缺少依據 1 處

```text
操作位置：診所登入頁 /login 感應刷卡送出
├─ 🟣 複用｜[Middleware] 取值：讀取或生成請求 Trace ID 並寫入回應 X-Trace-Id (trace_id.py:L48–66) [共用: TraceIdMiddleware] [01_01/D-03]
├─ 🟣 複用｜[Middleware] 驗證：CSRF 自訂 Header（X-Requested-With: MedHub，缺漏回 403） (csrf_header.py:L37–55) [共用: CsrfHeaderMiddleware] [01_02/D-04]
├─ 🟢 新增｜[Controller] POST /api/v1/auth/login/badge（公開、診所層專用） (auth_controller.py:L95–101) [PRD 01 §4.3]
├─ 🟢 新增｜[Controller] 取值：從 Request 擷取來源 IP（request.client.host）與 User-Agent 傳入刷卡登入命令 (auth_controller.py:L102–109) ⚠️ 缺少依據
│  ├─ 🟢 新增｜[UseCase] 取值驗證：查預設診所是否開啟員工卡登入並先備妥末 4 碼遮罩（allow_badge_login=False → 寫 LOGIN_FAILED → 403 BADGE_LOGIN_DISABLED） (login_with_badge_use_case.py:L57–81) [01_02/D-11][01_02/D-05] [PRD 01 §4.2][PRD 01 §4.3][PRD 01 §4.6]
│  ├─ 🟣 複用｜[UseCase] 標準化卡號（trim）計算 HMAC-SHA256 雜湊 (login_with_badge_use_case.py:L84–85) [共用: CredentialHasher] [01_02/D-05]
│  ├─ 🟣 複用｜[UseCase] 取值驗證：反查有效綁定持卡人與角色（查無卡或已停用 E11 → 寫 LOGIN_FAILED 僅記 displayHint → 401 INVALID_BADGE_CREDENTIAL） (login_with_badge_use_case.py:L88–120) [共用: StaffQueryService.verify_badge_credential] [01_02/D-05][01_02/D-21][01_02/D-11] [PRD 01 §4.3][PRD 01 E11]
│  ├─ 🟣 複用｜[UseCase] 建立全新 Redis Opaque Session 並註冊至 user_sessions 裝置集合 (login_with_badge_use_case.py:L123–129) [共用: SessionCommandService] [01_02/D-03]
│  ├─ 🟣 複用｜[UseCase] 寫入 LOGIN_SUCCEEDED 稽核（authMethod=STAFF_BADGE, displayHint） (login_with_badge_use_case.py:L132–152) [共用: WriteAuditLogUseCase] [01_02/D-03] [PRD 01 §4.6]
│  └─ 🟢 新增｜[UseCase] 解析即時 Hybrid RBAC 權限並組裝 CurrentUserResponseDto 及新 session_id 回傳 Controller (login_with_badge_use_case.py:L155–174) [01_03/D-07][01_03/D-01]
└─ 🟢 新增｜[Controller] 寫入 HttpOnly/SameSite=Lax medhub_session Cookie 並回傳 200 CurrentUserResponseDto（camelCase） (auth_controller.py:L110–111) [01_02/D-03][01_01/D-06]
```

### 05｜GET /api/v1/auth/me — 取得目前登入者資訊與權限上下文（🟢 新增｜✅ `01_02`、`01_03` 實作核實）
- **操作位置**：前端 App 初始化、路由守門切換（`AuthGuard`）與個人設定頁 `/settings/profile` 載入
- **真實入口**：`GET /api/v1/auth/me`（`modules/auth/controllers/auth_controller.py` → `auth/guards.py` → `get_current_user_profile_query_use_case.py` → `ClinicQueryService` / `StaffQueryService`）
- **輸入／回傳摘要**：Cookie `medhub_session`；成功回 `200` + `CurrentUserResponseDto`（身分、角色、Hybrid RBAC 語意化權限清單、`mustChangePassword`、`effectiveLocale`、綁卡末 4 碼提示、`01_03` 補個人基本擴充欄位）；未登入／失效回 `401`。
- **快取／外部副作用**：唯讀查 Redis Session 與 PostgreSQL 最新帳號／角色／個人覆寫／診所快照；若帳號已停用則立即刪除該筆 Redis Session。
- **統計與依據**：執行節點 `6` 個｜✅ 全數有依據且已審核

```text
操作位置：前端 App 初始化 / 路由守門 / 個人設定頁 /settings/profile（Hybrid RBAC 覆寫同步套用於 03 帳密登入、04 刷卡登入、08 改密）
├─ 🟣 複用｜[Middleware] 取值：讀取或生成請求 Trace ID 並寫入回應 X-Trace-Id (trace_id.py:L48–66) [共用: TraceIdMiddleware] [01_01/D-03]
├─ 🟣 複用｜[Guard] 取值驗證：認證守門（驗 Cookie、Redis Session、帳號啟用與 Hybrid RBAC 權限；白名單允許 mustChangePassword=True） (guards.py:L46–48) [共用: auth/guards.py] [01_02/D-03][01_02/D-12][01_02/D-14][01_02/D-06][01_02/D-25][01_03/D-07] [PRD 01 §2][PRD 01 §4.4][PRD 01 E11][PRD 01 E12]
└─ 🟢 新增｜[Controller] GET /api/v1/auth/me（需已登入，白名單允許 mustChangePassword=true，轉交 UseCase） (auth_controller.py:L119–126) [01_02/D-14] [PRD 01 §4.4][PRD 01 E12]
   ├─ 🟢 新增｜[UseCase] 取值：查詢診所預設語系與顯示名稱（平台帳號亦以預設單診所語系作保底） (get_current_user_profile_query_use_case.py:L22–34) [01_02/D-22] [PRD 01 §4.5]
   ├─ 🟢 新增｜[UseCase] 取值：查詢綁卡末 4 碼提示與個人基本擴充欄位（絕不揭露原始卡號） (get_current_user_profile_query_use_case.py:L37–42) [01_02/D-05][01_03/D-01] [PRD 01 §4.4]
   └─ 🟢 新增｜[UseCase] 計算 effectiveLocale（個人偏好 > 診所預設）並回傳 200 CurrentUserResponseDto（camelCase） (get_current_user_profile_query_use_case.py:L45–72) [01_02/D-22][01_03/D-01][01_01/D-06] [PRD 01 §4.5]
```

### 06｜POST /api/v1/auth/logout — 單裝置登出（🟢 新增｜✅ `01_02` 實作核實）
- **操作位置**：頂部導覽列「登出」按鈕（含 `/force-change-password` 強制改密頁）
- **真實入口**：`POST /api/v1/auth/logout`（`modules/auth/controllers/auth_controller.py` → `logout_use_case.py` → `SessionCommandService` / `WriteAuditLogUseCase`）
- **輸入／回傳摘要**：無請求 Body；回傳 `200` + `{ ok: true }` 並清除 `medhub_session` Cookie。
- **快取／外部副作用**：僅刪除目前裝置之 Redis Session 並從 `user_sessions` 集合移除（不影響同帳號其他裝置），並寫入 `LOGOUT` 稽核。
- **統計與依據**：執行節點 `8` 個｜✅ 全數有依據且已審核

```text
操作位置：頂部導覽列「登出」按鈕（含強制改密頁）
├─ 🟣 複用｜[Middleware] 取值：讀取或生成請求 Trace ID 並寫入回應 X-Trace-Id (trace_id.py:L48–66) [共用: TraceIdMiddleware] [01_01/D-03]
├─ 🟣 複用｜[Middleware] 驗證：CSRF 自訂 Header（X-Requested-With: MedHub，缺漏回 403） (csrf_header.py:L37–55) [共用: CsrfHeaderMiddleware] [01_02/D-04]
├─ 🟣 複用｜[Guard] 取值驗證：認證守門（驗 Cookie、Redis Session、帳號啟用與 Hybrid RBAC 權限；白名單允許 mustChangePassword=True） (guards.py:L46–48) [共用: auth/guards.py] [01_02/D-03][01_02/D-12][01_02/D-14]
├─ 🟢 新增｜[Controller] POST /api/v1/auth/logout（需已登入，白名單允許 mustChangePassword=true，轉交 LogoutUseCase） (auth_controller.py:L134–140) [01_02/D-14] [PRD 01 §4.4]
│  ├─ 🟣 複用｜[UseCase] 刪除目前裝置 Redis Session 並從 user_sessions 集合移除 (logout_use_case.py:L26–29) [共用: SessionCommandService] [01_02/D-23][01_02/D-03]
│  ├─ 🟣 複用｜[UseCase] 判定操作者 Scope 並寫入 LOGOUT 安全稽核紀錄 (logout_use_case.py:L32–49) [共用: WriteAuditLogUseCase] [01_02/D-23] [PRD 01 §4.6]
│  └─ 🟢 新增｜[UseCase] 回傳 MessageResponseDto(ok=True) 供 Controller 清除本機 Cookie (logout_use_case.py:L52) [01_02/D-23][01_01/D-06]
└─ 🟢 新增｜[Controller] 清除 medhub_session Cookie 並回傳 200 { ok: true } (auth_controller.py:L141–142) [01_02/D-23][01_01/D-06]
```

### 07｜POST /api/v1/auth/logout-all — 一鍵登出全部裝置（🟢 新增｜✅ `01_02` 實作核實）
- **操作位置**：個人設定頁 `/settings/profile`「一鍵登出全部裝置」按鈕（亦允許強制改密頁呼叫）
- **真實入口**：`POST /api/v1/auth/logout-all`（`modules/auth/controllers/auth_controller.py` → `logout_all_devices_use_case.py` → `RevokeAllUserSessionsUseCase` / `WriteAuditLogUseCase`）
- **輸入／回傳摘要**：無請求 Body；回傳 `200` + `{ ok: true, revokedCount }` 並清除 `medhub_session` Cookie。
- **快取／外部副作用**：透過 Redis `SMEMBERS` ＋ Pipeline 批次刪除該帳號所有裝置 Session（0 秒全裝置即時失效），並寫入 `LOGOUT_ALL_DEVICES` 稽核。
- **統計與依據**：執行節點 `8` 個｜✅ 全數有依據且已審核

```text
操作位置：個人設定頁 /settings/profile「一鍵登出全部裝置」按鈕
├─ 🟣 複用｜[Middleware] 取值：讀取或生成請求 Trace ID 並寫入回應 X-Trace-Id (trace_id.py:L48–66) [共用: TraceIdMiddleware] [01_01/D-03]
├─ 🟣 複用｜[Middleware] 驗證：CSRF 自訂 Header（X-Requested-With: MedHub，缺漏回 403） (csrf_header.py:L37–55) [共用: CsrfHeaderMiddleware] [01_02/D-04]
├─ 🟣 複用｜[Guard] 取值驗證：認證守門（驗 Cookie、Redis Session、帳號啟用與 Hybrid RBAC 權限；白名單允許 mustChangePassword=True） (guards.py:L46–48) [共用: auth/guards.py] [01_02/D-03][01_02/D-12][01_02/D-14]
├─ 🟢 新增｜[Controller] POST /api/v1/auth/logout-all（需已登入，白名單允許 mustChangePassword=true，轉交 UseCase） (auth_controller.py:L150–156) [01_02/D-14] [PRD 01 §4.4]
│  ├─ 🟣 複用｜[UseCase] 批次撤銷該帳號所有裝置 Redis Session（SMEMBERS + Pipeline DEL） (logout_all_devices_use_case.py:L28) [共用: RevokeAllUserSessionsUseCase] [01_02/D-24][01_02/D-03]
│  ├─ 🟣 複用｜[UseCase] 判定操作者 Scope 並寫入 LOGOUT_ALL_DEVICES 安全稽核紀錄（含 revokedCount） (logout_all_devices_use_case.py:L31–48) [共用: WriteAuditLogUseCase] [01_02/D-24] [PRD 01 §4.6]
│  └─ 🟢 新增｜[UseCase] 回傳 LogoutAllResponseDto(ok=True, revokedCount) 供 Controller 清除本機 Cookie (logout_all_devices_use_case.py:L51) [01_02/D-24][01_01/D-06]
└─ 🟢 新增｜[Controller] 清除 medhub_session Cookie 並回傳 200 { ok: true, revokedCount } (auth_controller.py:L157–158) [01_02/D-24][01_01/D-06]
```

### 08｜POST /api/v1/me/change-password — 自行／首登強制改密（🟢 新增｜✅ `01_02` 實作核實）
- **操作位置**：首次／重設後強制改密頁 `/force-change-password`，或個人設定頁 `/settings/profile`「修改密碼」表單
- **真實入口**：`POST /api/v1/me/change-password`（`modules/auth/controllers/profile_controller.py` → `change_own_password_use_case.py` → `UpdateUserPasswordUseCase` / `WriteAuditLogUseCase` / `RevokeAllUserSessionsUseCase` / `SessionCommandService`）
- **輸入／回傳摘要**：`{ currentPassword, newPassword }`；成功回 `200` + `CurrentUserResponseDto` 並以 `Set-Cookie` 寫入輪換後全新 Session；規則不符回 `400`（`PASSWORD_TOO_SHORT` / `PASSWORD_NOT_SET` / `CURRENT_PASSWORD_INCORRECT` / `PASSWORD_SAME_AS_TEMPORARY`）。
- **快取／外部副作用**：單一 PostgreSQL Transaction 更新密碼雜湊、清除 `must_change_password` 並寫入 `PASSWORD_CHANGED` 稽核；提交後撤銷所有舊裝置 Redis Session 並立即為目前裝置頒發全新 Session。
- **統計與依據**：執行節點 `16` 個｜⚠️ 缺少依據 1 處

```text
操作位置：/force-change-password 或 /settings/profile「修改密碼」送出
├─ 🟣 複用｜[Middleware] 取值：讀取或生成請求 Trace ID 並寫入回應 X-Trace-Id (trace_id.py:L48–66) [共用: TraceIdMiddleware] [01_01/D-03]
├─ 🟣 複用｜[Middleware] 驗證：CSRF 自訂 Header（X-Requested-With: MedHub，缺漏回 403） (csrf_header.py:L37–55) [共用: CsrfHeaderMiddleware] [01_02/D-04]
├─ 🟣 複用｜[Guard] 取值驗證：認證守門（驗 Cookie、Redis Session、帳號啟用與 Hybrid RBAC 權限；白名單允許 mustChangePassword=True） (guards.py:L46–48) [共用: auth/guards.py] [01_02/D-03][01_02/D-12][01_02/D-14]
├─ 🟢 新增｜[Controller] POST /api/v1/me/change-password（需已登入，白名單允許 mustChangePassword=true，轉交 UseCase） (profile_controller.py:L40–53) [01_02/D-14] [PRD 01 §4.3][PRD 01 §4.4]
│  ├─ 🟢 新增｜[UseCase] 驗證：驗證新密碼長度 >= 8 碼（不強迫大小寫符號；不足 → 400 PASSWORD_TOO_SHORT） (change_own_password_use_case.py:L63–71) [01_02/D-26] [PRD 01 §4.3]
│  ├─ 🟢 新增｜[UseCase] 取值驗證：查詢目前登入者最新帳號快照，驗帳號仍啟用（否則 401 SESSION_REVOKED）且已設密碼（E9 僅卡未設密 → 400 PASSWORD_NOT_SET） (change_own_password_use_case.py:L74–86) [01_02/D-26][01_02/D-12] [PRD 01 §4.4][PRD 01 E9][PRD 01 E11]
│  ├─ 🟣 複用｜[UseCase] 驗證：以 Argon2id 驗證舊密碼與現有 password_hash 相符（不符 → 400 CURRENT_PASSWORD_INCORRECT） (change_own_password_use_case.py:L89–98) [共用: PasswordHasher] [01_02/D-26][01_02/D-02] [PRD 01 §4.4]
│  ├─ 🟢 新增｜[UseCase] 驗證：若為首次／重設強制改密（must_change_password=True），新密碼不可與臨時密碼相同（相同 → 400 PASSWORD_SAME_AS_TEMPORARY） (change_own_password_use_case.py:L101–107) [01_02/D-26] [PRD 01 §4.3]
│  ├─ 🟣 複用｜[UseCase] 於 thread pool 以 Argon2id 計算新密碼雜湊 (change_own_password_use_case.py:L110) [共用: PasswordHasher] [01_02/D-02]
│  ├─ 🟢 新增｜[UseCase] 開啟單一 UnitOfWork 交易：更新 password_hash 與 must_change_password=False（UpdateUserPasswordUseCase） (change_own_password_use_case.py:L113–126) [01_02/D-27][01_01/D-12] [PRD 01 §4.3]
│  ├─ 🟣 複用｜[UseCase] 同交易寫入 PASSWORD_CHANGED 稽核（標註 wasForcedFirstLogin） (change_own_password_use_case.py:L127–141) [共用: WriteAuditLogUseCase] [01_02/D-27] [PRD 01 §4.6]
│  ├─ 🟣 複用｜[UseCase] 交易提交後執行 Session 輪換：撤銷所有舊裝置 Redis Session（防 Session Fixation） (change_own_password_use_case.py:L144) [共用: RevokeAllUserSessionsUseCase] [01_02/D-13][01_02/D-24]
│  ├─ 🟢 新增｜[UseCase] 取值：解析原 Session 之 auth_method（若 ValueError 靜默降級為 AuthMethod.PASSWORD，並延續原 used_rescue_channel） (change_own_password_use_case.py:L145–148) ⚠️ 缺少依據
│  ├─ 🟣 複用｜[UseCase] 立即為目前裝置建立全新 session_id 並註冊 user_sessions 集合 (change_own_password_use_case.py:L149–155) [共用: SessionCommandService] [01_02/D-13][01_02/D-03]
│  └─ 🟢 新增｜[UseCase] 重算 Hybrid RBAC 權限並組裝更新後之 CurrentUserResponseDto 與新 session_id 回傳 Controller (change_own_password_use_case.py:L158–177) [01_03/D-07][01_03/D-01]
└─ 🟢 新增｜[Controller] 以 Set-Cookie 寫入輪換後全新 HttpOnly Session 並回傳 200 CurrentUserResponseDto（camelCase） (profile_controller.py:L54–55) [01_02/D-13][01_01/D-06]
```

### 09｜PATCH /api/v1/me/locale — 更新個人介面語系偏好（🟢 新增｜✅ `01_02` 實作核實）
- **操作位置**：個人設定頁 `/settings/profile`「介面語系」切換
- **真實入口**：`PATCH /api/v1/me/locale`（`modules/auth/controllers/profile_controller.py` → `update_own_locale_use_case.py` → `UpdateUserLocaleUseCase` / `WriteAuditLogUseCase`）
- **輸入／回傳摘要**：`{ locale: "en" | "zh-TW" | "zh-CN" }`；成功回 `200` + `{ preferredLocale, effectiveLocale }`，前端同步覆寫 `useLocaleStore`。
- **快取／外部副作用**：單一 PostgreSQL Transaction 更新 `users.preferred_locale` 並寫入 `LOCALE_UPDATED` 稽核。
- **統計與依據**：執行節點 `7` 個｜✅ 全數有依據且已審核

```text
操作位置：個人設定頁 /settings/profile「介面語系」切換送出
├─ 🟣 複用｜[Middleware] 取值：讀取或生成請求 Trace ID 並寫入回應 X-Trace-Id (trace_id.py:L48–66) [共用: TraceIdMiddleware] [01_01/D-03]
├─ 🟣 複用｜[Middleware] 驗證：CSRF 自訂 Header（X-Requested-With: MedHub，缺漏回 403） (csrf_header.py:L37–55) [共用: CsrfHeaderMiddleware] [01_02/D-04]
├─ 🟣 複用｜[Guard] 取值驗證：標準認證守門（驗 Redis Session、帳號啟用、權限與 mustChangePassword=False，受 E12 保護） (guards.py:L55–61) [共用: auth/guards.py] [01_02/D-03][01_02/D-12][01_02/D-14]
└─ 🟢 新增｜[Controller] 驗證：PATCH /api/v1/me/locale（驗證輸入 locale 屬 en / zh-TW / zh-CN StrEnum，轉交 UseCase） (profile_controller.py:L63–73) [01_02/D-14][01_02/D-28][01_01/D-07] [PRD 01 §4.4][PRD 01 §4.5]
   ├─ 🟢 新增｜[UseCase] 留存原語系偏好並開啟單一 UnitOfWork 交易，更新 users.preferred_locale（UpdateUserLocaleUseCase） (update_own_locale_use_case.py:L40–56) [01_02/D-28][01_01/D-12] [PRD 01 §4.4]
   ├─ 🟣 複用｜[UseCase] 同交易寫入 LOCALE_UPDATED 稽核 (update_own_locale_use_case.py:L57–71) [共用: WriteAuditLogUseCase] [01_02/D-28]
   └─ 🟢 新增｜[UseCase] 提交交易並回傳 200 UpdateLocaleResponseDto（{ preferredLocale, effectiveLocale }，camelCase） (update_own_locale_use_case.py:L74–77) [01_02/D-28][01_01/D-06][01_01/D-19]
```

### 10｜POST /api/v1/platform/auth/login — 平台管理員獨立登入（🟢 新增｜✅ `01_02` 實作核實）
- **操作位置**：平台管理員獨立登入頁 `/platform/login`（`apps/web/src/features/platform/pages/PlatformLoginPage.tsx`）
- **真實入口**：`POST /api/v1/platform/auth/login`（`modules/platform/controllers/platform_controller.py` → `platform_login_use_case.py` → `StaffQueryService` / `CreateSessionUseCase` / `WriteAuditLogUseCase`）
- **輸入／回傳摘要**：`{ email, password }`；成功回 `200` + `CurrentUserResponseDto`（`accountScope: "PLATFORM"`）並設 `HttpOnly` Cookie；帳密不符或診所帳號誤打一律回 `401 INVALID_CREDENTIALS`。
- **快取／外部副作用**：建立 `accountScope=PLATFORM` 之 Redis Session 與集合索引，並寫入 PostgreSQL `audit_logs`。
- **統計與依據**：執行節點 `10` 個｜⚠️ 缺少依據 1 處

```text
操作位置：平台管理員獨立登入頁 /platform/login 送出 [01_02/D-09]
├─ 🟣 複用｜[Middleware] 取值：讀取或生成請求 Trace ID 並寫入回應 X-Trace-Id (trace_id.py:L48–66) [共用: TraceIdMiddleware] [01_01/D-03]
├─ 🟣 複用｜[Middleware] 驗證：CSRF 自訂 Header（X-Requested-With: MedHub，缺漏回 403） (csrf_header.py:L37–55) [共用: CsrfHeaderMiddleware] [01_02/D-04]
├─ 🟢 新增｜[Controller] POST /api/v1/platform/auth/login（公開、平台層專屬，不受診所開關影響） (platform_controller.py:L52–58) [01_02/D-09] [PRD 01 §2][PRD 01 E6]
├─ 🟢 新增｜[Controller] 取值：從 Request 擷取來源 IP（request.client.host）與 User-Agent 傳入平台登入命令 (platform_controller.py:L59–68) ⚠️ 缺少依據
│  ├─ 🟢 新增｜[UseCase] 取值：將 Email 去空白轉小寫正規化，嚴格僅查詢 account_scope=PLATFORM 之帳號（StaffQueryService） (platform_login_use_case.py:L55–60) [01_02/D-09][01_02/D-19]
│  ├─ 🟣 複用｜[UseCase] 驗證：帳號存在、啟用且 Argon2id 密碼相符（任一不符含診所帳號誤打 → 寫 LOGIN_FAILED → 401 INVALID_CREDENTIALS） (platform_login_use_case.py:L63–98) [共用: PasswordHasher] [01_02/D-09][01_02/D-02][01_02/D-11]
│  ├─ 🟣 複用｜[UseCase] 跨 Boundary 建立 PLATFORM 專屬 Redis Session（clinicId=null）並註冊集合 (platform_login_use_case.py:L101–109) [共用: CreateSessionUseCase] [01_02/D-03][01_02/D-01]
│  ├─ 🟣 複用｜[UseCase] 寫入 LOGIN_SUCCEEDED 稽核（actorScope=PLATFORM, authMethod=PASSWORD） (platform_login_use_case.py:L113–129) [共用: WriteAuditLogUseCase] [01_02/D-03] [PRD 01 §4.6]
│  └─ 🟢 新增｜[UseCase] 組裝 PLATFORM 權限之 CurrentUserResponseDto 與新 session_id 回傳 Controller (platform_login_use_case.py:L132–147) [01_02/D-09]
└─ 🟢 新增｜[Controller] 寫入 HttpOnly/SameSite=Lax Cookie 並回傳 200 CurrentUserResponseDto（camelCase） (platform_controller.py:L69–70) [01_02/D-09][01_02/D-03][01_01/D-06]
```

### 11｜GET /api/v1/platform/clinic-owners — 查詢診所負責人清單與登入模式摘要（🟢 新增｜✅ `01_02` 實作核實）
- **操作位置**：平台管理員專區 `/platform`（`apps/web/src/features/platform/pages/PlatformConsolePage.tsx`）載入時
- **真實入口**：`GET /api/v1/platform/clinic-owners`（`modules/platform/controllers/platform_controller.py` → `platform_list_clinic_owners_query_use_case.py` → `ClinicQueryService` / `StaffQueryService.list_clinic_owners`）
- **輸入／回傳摘要**：Cookie（平台 Session）；回傳 `200` + `PlatformClinicOwnerListResponseDto`（診所登入模式摘要與僅限 `CLINIC_OWNER` 清單，不含一般員工與任何臨床資料）。
- **快取／外部副作用**：唯讀查詢，無寫入副作用。
- **統計與依據**：執行節點 `6` 個｜✅ 全數有依據且已審核

```text
操作位置：平台管理員專區 /platform 載入 [01_02/D-29]
├─ 🟣 複用｜[Middleware] 取值：讀取或生成請求 Trace ID 並寫入回應 X-Trace-Id (trace_id.py:L48–66) [共用: TraceIdMiddleware] [01_01/D-03]
├─ 🟣 複用｜[Guard] 取值驗證：認證與權限守門（驗 PLATFORM Scope ＋ PLATFORM_OWNER_MANAGE） (guards.py:L101–120) [共用: require_permissions] [01_02/D-06][01_02/D-03][01_02/D-12] [PRD 01 §2]
└─ 🟢 新增｜[Controller] GET /api/v1/platform/clinic-owners（限平台管理員，轉交 UseCase） (platform_controller.py:L78–93) [01_02/D-29] [PRD 01 §2]
   ├─ 🟢 新增｜[UseCase] 取值：查詢預設單診所登入模式摘要（ClinicQueryService） (platform_list_clinic_owners_query_use_case.py:L22) [01_02/D-29]
   ├─ 🟢 新增｜[UseCase] 取值：僅查詢本診所具 CLINIC_OWNER 之帳號清單與綁卡末 4 碼提示（StaffQueryService.list_clinic_owners） (platform_list_clinic_owners_query_use_case.py:L25) [01_02/D-29][01_02/D-05] [PRD 01 §2]
   └─ 🟢 新增｜[UseCase] 組裝回傳 200 PlatformClinicOwnerListResponseDto（camelCase） (platform_list_clinic_owners_query_use_case.py:L28–31) [01_02/D-29][01_01/D-06]
```

### 12｜POST /api/v1/platform/clinic-owners — 建立診所負責人與一次性臨時密碼（🟢 新增｜✅ `01_02` 實作核實）
- **操作位置**：平台管理員專區 `/platform`「建立診所負責人」表單送出
- **真實入口**：`POST /api/v1/platform/clinic-owners`（`modules/platform/controllers/platform_controller.py` → `platform_create_clinic_owner_use_case.py` → `CreateClinicOwnerUseCase` / `WriteAuditLogUseCase`）
- **輸入／回傳摘要**：`{ email, displayName }`；成功回 `201` + `CreateClinicOwnerResponseDto`（含僅顯示一次之 12 碼 `temporaryPassword`）；重複 Email（含已停用 E10）回 `409 EMAIL_ALREADY_EXISTS`。
- **快取／外部副作用**：單一 PostgreSQL Transaction 建立診所負責人帳號與 `CLINIC_OWNER` 角色，並同交易寫入帶目標診所 `clinic_id` 之 `PLATFORM_OWNER_CREATED` 稽核。
- **統計與依據**：執行節點 `9` 個｜✅ 全數有依據且已審核

```text
操作位置：平台管理員專區 /platform「建立診所負責人」送出
├─ 🟣 複用｜[Middleware] 取值：讀取或生成請求 Trace ID 並寫入回應 X-Trace-Id (trace_id.py:L48–66) [共用: TraceIdMiddleware] [01_01/D-03]
├─ 🟣 複用｜[Middleware] 驗證：CSRF 自訂 Header（X-Requested-With: MedHub，缺漏回 403） (csrf_header.py:L37–55) [共用: CsrfHeaderMiddleware] [01_02/D-04]
├─ 🟣 複用｜[Guard] 取值驗證：認證與權限守門（驗 PLATFORM Scope ＋ PLATFORM_OWNER_MANAGE） (guards.py:L101–120) [共用: require_permissions] [01_02/D-06][01_02/D-03][01_02/D-12] [PRD 01 §2]
└─ 🟢 新增｜[Controller] POST /api/v1/platform/clinic-owners（限平台管理員，轉交 UseCase） (platform_controller.py:L102–124) [PRD 01 §2][PRD 01 §3.1]
   ├─ 🟢 新增｜[UseCase] 取值：查詢預設單診所主檔（ClinicQueryService） (platform_create_clinic_owner_use_case.py:L52) [01_02/D-17]
   ├─ 🟣 複用｜[UseCase] 產生 12 碼無混淆一次性臨時密碼並於 thread pool 計算 Argon2id 雜湊 (platform_create_clinic_owner_use_case.py:L55–56) [共用: PasswordHasher] [01_02/D-17][01_02/D-02] [PRD 01 §4.3]
   ├─ 🟢 新增｜[UseCase] 開啟單一 UnitOfWork 交易，呼叫 CreateClinicOwnerUseCase 驗 E10 Email 唯一（撞重 409 EMAIL_ALREADY_EXISTS）並建立 CLINIC_OWNER（must_change_password=True） (platform_create_clinic_owner_use_case.py:L60–68) [01_02/D-30][01_02/D-19][01_01/D-12] [PRD 01 E10]
   ├─ 🟣 複用｜[UseCase] 同交易寫入 PLATFORM_OWNER_CREATED 稽核（帶 clinic_id、target_is_clinic_owner=True，絕不記臨時密碼明文） (platform_create_clinic_owner_use_case.py:L69–88) [共用: WriteAuditLogUseCase] [01_02/D-17][01_02/D-30] [PRD 01 §2][PRD 01 §4.6]
   └─ 🟢 新增｜[UseCase] 提交交易並回傳 201 CreateClinicOwnerResponseDto（含僅顯示一次之 temporaryPassword，camelCase） (platform_create_clinic_owner_use_case.py:L91–94) [01_02/D-17][01_01/D-06]
```

### 13｜POST /api/v1/platform/clinic-owners/{userId}/rescue — E6 緊急救援診所負責人（🟢 新增｜✅ `01_02` 實作核實）
- **操作位置**：平台管理員專區 `/platform` 選定負責人點擊「緊急救援」並填寫原因送出
- **真實入口**：`POST /api/v1/platform/clinic-owners/{userId}/rescue`（`modules/platform/controllers/platform_controller.py` → `platform_rescue_clinic_owner_use_case.py` → `ResetOwnerPasswordForRescueUseCase` / `WriteAuditLogUseCase` / `RevokeAllUserSessionsUseCase`）
- **輸入／回傳摘要**：`{ reason }`；成功回 `200` + `RescueClinicOwnerResponseDto`（負責人資料、僅顯示一次之 12 碼 `temporaryPassword` 與 `rescueExpiresAt`）；目標非有效負責人回 `400 TARGET_NOT_ACTIVE_OWNER`。
- **快取／外部副作用**：單一 PostgreSQL Transaction 重設臨時密碼、寫入 24 小時救援截止時間與高敏感 `PLATFORM_OWNER_RESCUED` 稽核；提交後撤銷該負責人所有舊裝置 Redis Session。
- **統計與依據**：執行節點 `11` 個｜✅ 全數有依據且已審核

```text
操作位置：平台管理員專區 /platform 點擊負責人「緊急救援」填原因送出
├─ 🟣 複用｜[Middleware] 取值：讀取或生成請求 Trace ID 並寫入回應 X-Trace-Id (trace_id.py:L48–66) [共用: TraceIdMiddleware] [01_01/D-03]
├─ 🟣 複用｜[Middleware] 驗證：CSRF 自訂 Header（X-Requested-With: MedHub，缺漏回 403） (csrf_header.py:L37–55) [共用: CsrfHeaderMiddleware] [01_02/D-04]
├─ 🟣 複用｜[Guard] 取值驗證：認證與權限守門（驗 PLATFORM Scope ＋ PLATFORM_OWNER_RESCUE） (guards.py:L101–120) [共用: require_permissions] [01_02/D-06][01_02/D-03][01_02/D-12] [PRD 01 §2]
└─ 🟢 新增｜[Controller] POST /api/v1/platform/clinic-owners/{userId}/rescue（限平台管理員 E6 緊急救援，轉交 UseCase） (platform_controller.py:L132–155) [01_02/D-20] [PRD 01 §2][PRD 01 E6]
   ├─ 🟢 新增｜[UseCase] 驗證：呼叫 PlatformCommandService.normalize_rescue_reason 去除空白並檢核救援原因不可為空（空白拋 400 VALIDATION_ERROR） (platform_rescue_clinic_owner_use_case.py:L64) [01_02/D-20][01_01/D-07] [PRD 01 §2][PRD 01 E6]
   ├─ 🟢 新增｜[UseCase] 取值驗證：查詢預設診所與目標 userId，驗證目標屬本診所、具 CLINIC_OWNER 且啟用（否則拋 400 TARGET_NOT_ACTIVE_OWNER） (platform_rescue_clinic_owner_use_case.py:L67–82) [01_02/D-20] [PRD 01 §2][PRD 01 E6]
   ├─ 🟣 複用｜[UseCase] 生成新 12 碼無混淆臨時密碼、Argon2id 雜湊與 24h 個人救援截止時間（calculate_rescue_expiry） (platform_rescue_clinic_owner_use_case.py:L85–87) [共用: PasswordHasher] [01_02/D-17][01_02/D-02][01_02/D-20][01_02/D-15]
   ├─ 🟢 新增｜[UseCase] 開啟單一 UnitOfWork 交易，重設 password_hash、must_change_password=True 與 password_rescue_expires_at（ResetOwnerPasswordForRescueUseCase） (platform_rescue_clinic_owner_use_case.py:L91–99) [01_02/D-20][01_02/D-15][01_01/D-12]
   ├─ 🟣 複用｜[UseCase] 同交易寫入高敏感 PLATFORM_OWNER_RESCUED 稽核（含 reason 與 rescueExpiresAt，絕不記明文密碼） (platform_rescue_clinic_owner_use_case.py:L100–120) [共用: WriteAuditLogUseCase] [01_02/D-20] [PRD 01 §2][PRD 01 §4.6][PRD 01 E6]
   ├─ 🟣 複用｜[UseCase] 交易提交後撤銷該負責人所有舊裝置 Redis Session（防遺失卡或舊工作階段遭濫用） (platform_rescue_clinic_owner_use_case.py:L123) [共用: RevokeAllUserSessionsUseCase] [01_02/D-20][01_02/D-24]
   └─ 🟢 新增｜[UseCase] 回傳 200 RescueClinicOwnerResponseDto（含僅顯示一次之 temporaryPassword 與 rescueExpiresAt，camelCase） (platform_rescue_clinic_owner_use_case.py:L126–130) [01_02/D-17][01_02/D-20][01_01/D-06]
```

### 14｜GET /api/v1/audit-logs — 唯讀查詢安全稽核紀錄（🟢 新增｜✅ `01_02` 實作核實）
- **操作位置**：安全稽核唯讀查詢頁 `/audit-logs`（`apps/web/src/features/audit/pages/AuditLogsPage.tsx`）載入或篩選查詢
- **真實入口**：`GET /api/v1/audit-logs`（`modules/audit/controllers/audit_controller.py` → `list_audit_logs_query_use_case.py` → `AuditQueryService` → `AuditRepository`）
- **輸入／回傳摘要**：Query 參數 `from`、`to`、`actorUserId`、`eventType`、`page`（預設 1）、`pageSize`（預設 20、上限 100）；回傳 `200` + `AuditLogListResponseDto`；無權限角色回 `403 FORBIDDEN`。
- **快取／外部副作用**：唯讀分頁查詢 PostgreSQL `audit_logs`（`AuditRepository` 嚴禁實作 UPDATE / DELETE），無寫入副作用。
- **統計與依據**：執行節點 `9` 個｜✅ 全數有依據且已審核

```text
操作位置：安全稽核唯讀查詢頁 /audit-logs 載入或篩選查詢
├─ 🟣 複用｜[Middleware] 取值：讀取或生成請求 Trace ID 並寫入回應 X-Trace-Id (trace_id.py:L48–66) [共用: TraceIdMiddleware] [01_01/D-03]
├─ 🟣 複用｜[Guard] 取值驗證：標準認證與權限守門（驗 CLINIC Scope、E12 及 AUDIT_READ_ALL 或 AUDIT_READ_STAFF，不足回 403） (guards.py:L101–120) [共用: require_permissions] [01_02/D-06][01_02/D-03][01_02/D-12][01_02/D-14][01_02/D-16] [PRD 01 §4.6]
└─ 🟢 新增｜[Controller] 驗證：GET /api/v1/audit-logs（驗證篩選與分頁參數：from/to、actorUserId、eventType StrEnum、page/pageSize，轉交 UseCase） (audit_controller.py:L26–54) [01_02/D-31][01_01/D-07] [PRD 01 §4.6]
   ├─ 🟢 新增｜[UseCase] 驗證：UseCase 層二次檢驗呼叫者為 CLINIC Scope、具 clinic_id 且持有 AUDIT_READ_ALL 或 AUDIT_READ_STAFF（否則 403 FORBIDDEN） (list_audit_logs_query_use_case.py:L35–46) [01_02/D-06][01_02/D-16] [PRD 01 §4.6]
   ├─ 🟢 新增｜[UseCase] 驗證：依權限判定查詢可見範圍旗標（AUDIT_READ_ALL 看全院含平台紀錄；僅 AUDIT_READ_STAFF 強制排除平台／政策／負責人紀錄） (list_audit_logs_query_use_case.py:L49) [01_02/D-16][01_02/D-30] [PRD 01 §2][PRD 01 §4.6][PRD 01 E2]
   ├─ 🟢 新增｜[UseCase] 組裝 ListAuditLogsQuery（帶入 clinic_id、可見範圍旗標、時間區間 from/to、actorUserId、eventType 與分頁參數） (list_audit_logs_query_use_case.py:L52–61) [01_02/D-31][01_02/D-16] [PRD 01 §4.6]
   └─ 🟢 新增｜[UseCase] 取值：呼叫 AuditQueryService.list_audit_logs 執行分級分頁唯讀查詢並回傳 (list_audit_logs_query_use_case.py:L64) [01_02/D-16][01_02/D-31] [PRD 01 §4.6]
      ├─ 🟢 新增｜[Service] 取值：於唯讀 Session 依角色分級 SQL WHERE 條件查詢 audit_logs 總筆數與清單（嚴禁 UPDATE/DELETE，created_at DESC） (audit_query_service.py:L20–30) [01_02/D-16][01_02/D-31] [PRD 01 §4.6][PRD 01 E2]
      └─ 🟢 新增｜[Service] 逐筆轉換為 AuditLogItemDto 並組裝回傳 200 AuditLogListResponseDto（camelCase） (audit_query_service.py:L32–54) [01_02/D-31][01_01/D-06]
```

### 15｜GET /api/v1/clinic/profile — 取得診所基本資料與診所端欄位規則（🟢 新增｜✅ `01_03` 實作核實）
- **操作位置**：診所負責人或管理員開啟 `/clinic/settings`（Tab 1 診所基本資料，`apps/web/src/features/clinic/pages/ClinicSettingsPage.tsx`）
- **真實入口**：`GET /api/v1/clinic/profile`（`modules/clinic/controllers/clinic_controller.py` → `get_clinic_profile_query_use_case.py` → `ClinicQueryService`）
- **輸入／回傳摘要**：無請求參數；回傳 `200 ClinicProfileResponseDto`（核心 4 欄＋4 預置擴充欄＋診所端 4 欄顯示／必填規則）。
- **快取／外部副作用**：唯讀查詢 PostgreSQL，無寫入副作用。
- **統計與依據**：執行節點 `9` 個｜⚠️ 缺少依據 2 處

```text
操作位置：診所負責人或管理員開啟 /clinic/settings（Tab 1 診所基本資料）
├─ 🟣 複用｜[Middleware] 取值：讀取或生成請求 Trace ID 並寫入回應 X-Trace-Id (trace_id.py:L48–66) [共用: TraceIdMiddleware] [01_01/D-03]
├─ 🟣 複用｜[Guard] 取值驗證：認證與權限守門（CLINIC_PROFILE_READ，含 E12 強制改密擋門） (guards.py:L101–120) [共用: require_permissions] [01_02/D-06][01_02/D-14] [PRD 01 §2]
└─ 🟢 新增｜[Controller] GET /api/v1/clinic/profile [clinic]（轉交 GetClinicProfileQueryUseCase） (clinic_controller.py:L52–64) [01_03/D-01] [PRD 01 §4.1 B]
   ├─ 🟢 新增｜[UseCase] 驗證：UseCase 層防衛性檢查 auth_context.clinic_id 不可為 None（缺漏拋 403 FORBIDDEN） (get_clinic_profile_query_use_case.py:L16–21) ⚠️ 缺少依據
   └─ 🟢 新增｜[UseCase] 取值：呼叫 ClinicQueryService.get_clinic_profile 取得診所主檔與診所端 4 欄規則 (get_clinic_profile_query_use_case.py:L22) [01_03/D-01] [PRD 01 §4.1 B]
      ├─ 🟢 新增｜[Service] 取值：依 clinic_id 讀取本診所主檔（含預設語系與 4 項預置擴充欄位） (clinic_query_service.py:L218) [01_03/D-01] [PRD 01 §4.1 B]
      ├─ 🟢 新增｜[Service] 驗證：若查無本診所主檔拋 404 RESOURCE_NOT_FOUND (clinic_query_service.py:L219–224) ⚠️ 缺少依據
      ├─ 🟣 複用｜[Service] 取值：查詢診所端欄位規則（scope=CLINIC，缺漏補預設全顯示選填） (clinic_query_service.py:L225–228) [共用: ClinicQueryService.get_field_settings] [01_03/D-01]
      └─ 🟢 新增｜[Service] 組裝回傳 200 ClinicProfileResponseDto（camelCase，含欄位值與診所端 4 欄規則） (clinic_query_service.py:L229) [01_03/D-01][01_01/D-06]
```

### 16｜PATCH /api/v1/clinic/profile — 更新診所基本資料（含診所預設語系）（🟢 新增｜✅ `01_03` 實作核實）
- **操作位置**：診所負責人於 `/clinic/settings`（Tab 1 診所基本資料，`ClinicProfileForm.tsx`）送出儲存
- **真實入口**：`PATCH /api/v1/clinic/profile`（`modules/clinic/controllers/clinic_controller.py` → `update_clinic_profile_use_case.py` → `ClinicQueryService` / `ClinicCommandService` / `WriteAuditLogUseCase`）
- **輸入／回傳摘要**：`UpdateClinicProfileRequestDto`（核心 4 欄含預設語系＋4 預置擴充欄）→ `200 ClinicProfileResponseDto`。
- **快取／外部副作用**：更新 `clinics` 主檔，並於同交易寫入 `CLINIC_PROFILE_UPDATED` 安全稽核前後值。
- **統計與依據**：執行節點 `12` 個｜⚠️ 缺少依據 2 處

```text
操作位置：診所負責人於 /clinic/settings Tab 1 送出修改診所基本資料
├─ 🟣 複用｜[Middleware] 取值：讀取或生成請求 Trace ID 並寫入回應 X-Trace-Id (trace_id.py:L48–66) [共用: TraceIdMiddleware] [01_01/D-03]
├─ 🟣 複用｜[Middleware] 驗證：CSRF 自訂 Header（X-Requested-With: MedHub，缺漏回 403） (csrf_header.py:L37–55) [共用: CsrfHeaderMiddleware] [01_02/D-04]
├─ 🟣 複用｜[Guard] 取值驗證：認證與權限守門（CLINIC_PROFILE_MANAGE，僅負責人可改） (guards.py:L101–120) [共用: require_permissions] [01_02/D-06] [PRD 01 §2]
└─ 🟢 新增｜[Controller] PATCH /api/v1/clinic/profile [clinic]（轉交 UpdateClinicProfileUseCase） (clinic_controller.py:L72–85) [01_03/D-04] [PRD 01 §4.1 B]
   ├─ 🟢 新增｜[UseCase] 驗證：UseCase 層防衛性檢查 auth_context.clinic_id 不可為 None（缺漏拋 403 FORBIDDEN） (update_clinic_profile_use_case.py:L35–40) ⚠️ 缺少依據
   ├─ 🟢 新增｜[UseCase] 驗證：呼叫 ClinicCommandService 檢核核心 4 欄非空、擴充欄 trim 與長度上限；醫事機構代碼轉大寫驗 ^[A-Z0-9]{10}$ (update_clinic_profile_use_case.py:L43) [01_03/D-02] [PRD 01 §4.1 B]
   ├─ 🟢 新增｜[UseCase] 開啟單一 UnitOfWork 交易，呼叫 ClinicCommandService.update_clinic_profile (update_clinic_profile_use_case.py:L47–55) [01_03/D-04][01_03/D-01][01_01/D-12]
   │  ├─ 🟢 新增｜[Service] 取值驗證：依 clinic_id 讀取診所主檔（查無拋 404 RESOURCE_NOT_FOUND） (clinic_command_service.py:L278–284) ⚠️ 缺少依據
   │  ├─ 🟣 複用｜[Service] 取值驗證：讀取現行診所端欄位規則，檢核可見且必填擴充欄不可為空（缺漏拋 400 REQUIRED_FIELD_MISSING） (clinic_command_service.py:L286–300) [共用: ClinicQueryService.get_field_settings] [01_03/D-01][01_03/D-05]
   │  └─ 🟢 新增｜[Service] 留存 before_data，更新 clinics 主檔（含 default_locale 單一修改出口）、產出 after_data 並組裝 DTO (clinic_command_service.py:L302–320) [01_03/D-04][01_03/D-01][01_03/D-14]
   ├─ 🟣 複用｜[UseCase] 同交易寫入 CLINIC_PROFILE_UPDATED 安全稽核（含 before_data / after_data） (update_clinic_profile_use_case.py:L58–72) [共用: WriteAuditLogUseCase] [01_03/D-14][01_02/D-16]
   └─ 🟢 新增｜[UseCase] 提交交易並回傳 200 最新 ClinicProfileResponseDto（camelCase） (update_clinic_profile_use_case.py:L75) [01_03/D-04][01_01/D-06]
```

### 17｜GET /api/v1/clinic/field-settings — 取得後台表單欄位顯示／必填規則（🟢 新增｜✅ `01_03` 實作核實）
- **操作位置**：診所負責人開 `/clinic/settings` Tab 2（`FieldSettingsEditor.tsx`），或負責人／管理員開 `/staff` 載入員工動態欄位規則
- **真實入口**：`GET /api/v1/clinic/field-settings`（`modules/clinic/controllers/clinic_controller.py` → `get_clinic_field_settings_query_use_case.py` → `ClinicQueryService`）
- **輸入／回傳摘要**：無請求參數；回傳 `200 ClinicFieldSettingsResponseDto`（核心鎖定 7 欄唯讀清單＋10 個預置擴充欄規則與 `requiredMode`）。
- **快取／外部副作用**：唯讀查詢 PostgreSQL，無寫入副作用。
- **統計與依據**：執行節點 `5` 個｜⚠️ 缺少依據 1 處

```text
操作位置：負責人開表單欄位規則 Tab，或負責人／管理員開員工表單載入動態規則
├─ 🟣 複用｜[Middleware] 取值：讀取或生成請求 Trace ID 並寫入回應 X-Trace-Id (trace_id.py:L48–66) [共用: TraceIdMiddleware] [01_01/D-03]
├─ 🟣 複用｜[Guard] 取值驗證：權限守門（CLINIC_PROFILE_READ / STAFF_MANAGE_GENERAL / STAFF_MANAGE_ALL 任一即可） (guards.py:L101–120) [共用: require_permissions] [01_02/D-06][01_03/D-05]
└─ 🟢 新增｜[Controller] GET /api/v1/clinic/field-settings [clinic]（轉交 GetClinicFieldSettingsQueryUseCase） (clinic_controller.py:L93–111) [01_03/D-01][01_03/D-05] [PRD 01 §4.1]
   ├─ 🟢 新增｜[UseCase] 驗證：UseCase 層防衛性檢查 auth_context.clinic_id 不可為 None（缺漏拋 403 FORBIDDEN） (get_clinic_field_settings_query_use_case.py:L16–21) ⚠️ 缺少依據
   └─ 🟣 複用｜[UseCase] 取值：查詢全部 10 項預置擴充欄位規則（缺漏補預設，附核心 7 欄唯讀與 requiredMode 元資料）並回傳 200 (get_clinic_field_settings_query_use_case.py:L22) [共用: ClinicQueryService.get_field_settings] [01_03/D-01][01_03/D-05][01_01/D-06]
```

### 18｜PUT /api/v1/clinic/field-settings — 整批更新預置擴充欄位顯示／必填規則（🟢 新增｜✅ `01_03` 實作核實）
- **操作位置**：診所負責人於 `/clinic/settings`（Tab 2 表單欄位規則，`FieldSettingsEditor.tsx`）送出儲存
- **真實入口**：`PUT /api/v1/clinic/field-settings`（`modules/clinic/controllers/clinic_controller.py` → `update_clinic_field_settings_use_case.py` → `ClinicCommandService` / `WriteAuditLogUseCase`）
- **輸入／回傳摘要**：`UpdateClinicFieldSettingsRequestDto`（10 欄白名單設定陣列）→ `200 ClinicFieldSettingsResponseDto`。
- **快取／外部副作用**：整批 Upsert `clinic_field_settings`，同交易寫入 `CLINIC_FIELD_SETTINGS_UPDATED` 安全稽核（僅負責人可查）。
- **統計與依據**：執行節點 `15` 個｜⚠️ 缺少依據 1 處

```text
操作位置：診所負責人於 /clinic/settings Tab 2 送出儲存欄位顯示／必填規則
├─ 🟣 複用｜[Middleware] 取值：讀取或生成請求 Trace ID 並寫入回應 X-Trace-Id (trace_id.py:L48–66) [共用: TraceIdMiddleware] [01_01/D-03]
├─ 🟣 複用｜[Middleware] 驗證：CSRF 自訂 Header（X-Requested-With: MedHub，缺漏回 403） (csrf_header.py:L37–55) [共用: CsrfHeaderMiddleware] [01_02/D-04]
├─ 🟣 複用｜[Guard] 取值驗證：認證與權限守門（CLINIC_PROFILE_MANAGE，僅負責人可改） (guards.py:L101–120) [共用: require_permissions] [01_02/D-06] [PRD 01 §2]
└─ 🟢 新增｜[Controller] PUT /api/v1/clinic/field-settings [clinic]（轉交 UpdateClinicFieldSettingsUseCase） (clinic_controller.py:L119–135) [01_03/D-01][01_03/D-05] [PRD 01 §4.1]
   ├─ 🟢 新增｜[UseCase] 驗證：UseCase 層防衛性檢查 auth_context.clinic_id 不可為 None（缺漏拋 403 FORBIDDEN） (update_clinic_field_settings_use_case.py:L38–43) ⚠️ 缺少依據
   ├─ 🟢 新增｜[UseCase] 驗證：呼叫 normalize_and_validate_field_settings_items 檢核白名單、管藥規則與隱藏自動清必填 (update_clinic_field_settings_use_case.py:L46) [01_03/D-01][01_03/D-05] [PRD 01 §4.1 C]
   │  ├─ 🟢 新增｜[Service] 驗證：逐筆檢核 (scope, field_key) 屬 10 欄預置白名單且無重複（核心 7 欄不可改，違規拋 400 FIELD_SETTING_RULE_VIOLATION） (clinic_command_service.py:L101–114) [01_03/D-01][01_03/D-05] [PRD 01 §4.1]
   │  ├─ 🟢 新增｜[Service] 驗證：檢核管藥執照（ALWAYS_OPTIONAL）禁設必填或必填角色，且一般 BOOLEAN 欄禁傳非空 required_roles（400 FIELD_SETTING_RULE_VIOLATION） (clinic_command_service.py:L117–134) [01_03/D-01][01_03/D-05] [PRD 01 §4.1 C]
   │  ├─ 🟢 新增｜[Service] 正規化防呆：凡 isVisible=False 者強制清除 isRequired=False 與 requiredRoles=[]（避免隱藏欄卡存檔） (clinic_command_service.py:L137–147) [01_03/D-05][01_03/D-01]
   │  └─ 🟢 新增｜[Service] 依欄位模式（BY_ROLE 去重排序合法角色 / ALWAYS_OPTIONAL 強制 False / BOOLEAN 保留 isRequired）組裝正規化列並回傳 (clinic_command_service.py:L149–184) [01_03/D-01][01_03/D-05] [PRD 01 §4.1 C]
   ├─ 🟢 新增｜[UseCase] 開啟單一 UnitOfWork 交易，呼叫 ClinicCommandService.update_field_settings (update_clinic_field_settings_use_case.py:L50–58) [01_03/D-01][01_01/D-12]
   │  ├─ 🟢 新增｜[Service] 取值：讀取既有 clinic_field_settings 規則並產出稽核用 before_data 快照 (clinic_command_service.py:L330–334) [01_03/D-01][01_03/D-14]
   │  └─ 🟢 新增｜[Service] 整批 Upsert 至 clinic_field_settings（由 DB CHECK 雙重把關），產出 after_data 並回傳 DTO (clinic_command_service.py:L336–341) [01_03/D-01][01_03/D-14]
   ├─ 🟣 複用｜[UseCase] 同交易寫入高敏感 CLINIC_FIELD_SETTINGS_UPDATED 安全稽核（僅負責人可見） (update_clinic_field_settings_use_case.py:L61–75) [共用: WriteAuditLogUseCase] [01_03/D-14][01_02/D-16]
   └─ 🟢 新增｜[UseCase] 提交交易並回傳 200 最新 ClinicFieldSettingsResponseDto（camelCase） (update_clinic_field_settings_use_case.py:L78) [01_03/D-05][01_01/D-06]
```

### 19｜GET /api/v1/clinic/policies — 取得高權限政策開關與防鎖死安全指標（🟢 新增｜✅ `01_03` 實作核實）
- **操作位置**：診所負責人開啟 `/clinic/settings`（Tab 3 高權限政策開關，`SecurityPoliciesPanel.tsx`；管理員完全不可見）
- **真實入口**：`GET /api/v1/clinic/policies`（`modules/clinic/controllers/clinic_controller.py` → `get_clinic_policies_query_use_case.py` → `ClinicQueryService` / `StaffQueryService`）
- **輸入／回傳摘要**：無請求參數；回傳 `200 ClinicPoliciesResponseDto`（`allowPasswordLogin`、`allowBadgeLogin`、`activeOwnerCount`、`activeBadgedOwnerCount`、`updatedAt`）。
- **快取／外部副作用**：唯讀查詢 PostgreSQL，無寫入副作用。
- **統計與依據**：執行節點 `8` 個｜⚠️ 缺少依據 1 處

```text
操作位置：診所負責人開啟 /clinic/settings（Tab 3 高權限政策開關）
├─ 🟣 複用｜[Middleware] 取值：讀取或生成請求 Trace ID 並寫入回應 X-Trace-Id (trace_id.py:L48–66) [共用: TraceIdMiddleware] [01_01/D-03]
├─ 🟣 複用｜[Guard] 取值驗證：認證與權限守門（CLINIC_POLICY_MANAGE，管理員直回 403） (guards.py:L101–120) [共用: require_permissions] [01_02/D-06] [PRD 01 §4.2]
└─ 🟢 新增｜[Controller] GET /api/v1/clinic/policies [clinic]（轉交 GetClinicPoliciesQueryUseCase） (clinic_controller.py:L143–155) [PRD 01 §4.2]
   ├─ 🟢 新增｜[UseCase] 驗證：UseCase 層防衛性檢查 auth_context.clinic_id 不可為 None（缺漏拋 403 FORBIDDEN） (get_clinic_policies_query_use_case.py:L24–29) ⚠️ 缺少依據
   ├─ 🟢 新增｜[UseCase] 取值：讀取本診所登入政策開關快照（ClinicQueryService.get_policy_snapshot） (get_clinic_policies_query_use_case.py:L33–36) [01_03/D-03] [PRD 01 §4.2]
   ├─ 🟢 新增｜[UseCase] 取值：跨 Boundary 統計本診所有效 CLINIC_OWNER 總數（activeOwnerCount） (get_clinic_policies_query_use_case.py:L39–42) [01_03/D-03] [PRD 01 §4.2]
   ├─ 🟣 複用｜[UseCase] 取值：跨 Boundary 統計已綁員工卡之有效負責人人數（E4 安全指標） (get_clinic_policies_query_use_case.py:L43–46) [共用: StaffQueryService.count_active_badged_owners] [01_03/D-03] [PRD 01 §4.2][PRD 01 E4]
   └─ 🟢 新增｜[UseCase] 組裝回傳 200 ClinicPoliciesResponseDto（camelCase，含防鎖死輔助指標） (get_clinic_policies_query_use_case.py:L49–55) [01_01/D-06] [PRD 01 §4.2]
```

### 20｜PATCH /api/v1/clinic/policies — 更新高權限政策開關（E3 / E4 ＋ 併發鎖）（🟢 新增｜✅ `01_03` 實作核實）
- **操作位置**：診所負責人於 `/clinic/settings`（Tab 3 高權限政策開關，`SecurityPoliciesPanel.tsx`）送出儲存
- **真實入口**：`PATCH /api/v1/clinic/policies`（`modules/clinic/controllers/clinic_controller.py` → `update_clinic_policies_use_case.py` → `LockClinicUseCase` / `StaffQueryService` / `ClinicCommandService` / `WriteAuditLogUseCase`）
- **輸入／回傳摘要**：`{ allowPasswordLogin, allowBadgeLogin }` → `200 ClinicPoliciesResponseDto`。
- **快取／外部副作用**：於 `FOR UPDATE` 行鎖交易內更新 `clinics` 登入政策，並寫入 `CLINIC_POLICY_UPDATED` 安全稽核（僅負責人可查）。
- **統計與依據**：執行節點 `16` 個｜⚠️ 缺少依據 2 處

```text
操作位置：診所負責人於 /clinic/settings Tab 3 變更登入方式開關並儲存
├─ 🟣 複用｜[Middleware] 取值：讀取或生成請求 Trace ID 並寫入回應 X-Trace-Id (trace_id.py:L48–66) [共用: TraceIdMiddleware] [01_01/D-03]
├─ 🟣 複用｜[Middleware] 驗證：CSRF 自訂 Header（X-Requested-With: MedHub，缺漏回 403） (csrf_header.py:L37–55) [共用: CsrfHeaderMiddleware] [01_02/D-04]
├─ 🟣 複用｜[Guard] 取值驗證：認證與權限守門（CLINIC_POLICY_MANAGE，僅負責人可改） (guards.py:L101–120) [共用: require_permissions] [01_02/D-06] [PRD 01 §4.2]
└─ 🟢 新增｜[Controller] PATCH /api/v1/clinic/policies [clinic]（轉交 UpdateClinicPoliciesUseCase） (clinic_controller.py:L163–176) [01_03/D-06] [PRD 01 §4.2][PRD 01 E3][PRD 01 E4]
   ├─ 🟢 新增｜[UseCase] 驗證：UseCase 層防衛性檢查 auth_context.clinic_id 不可為 None（缺漏拋 403 FORBIDDEN） (update_clinic_policies_use_case.py:L41–46) ⚠️ 缺少依據
   ├─ 🟣 複用｜[UseCase] 開啟交易首句執行 LockClinicUseCase（SELECT clinics FOR UPDATE）取得診所排他行鎖 (update_clinic_policies_use_case.py:L50–53) [共用: LockClinicUseCase] [01_03/D-03][01_03/D-06]
   ├─ 🟢 新增｜[UseCase] 驗證：驗證 E3：allowPasswordLogin 與 allowBadgeLogin 不可同時關閉（否則 400 AT_LEAST_ONE_LOGIN_METHOD_REQUIRED） (update_clinic_policies_use_case.py:L56–61) [PRD 01 E3]
   ├─ 🟢 新增｜[UseCase] 取值：同交易內跨 Boundary 統計本診所有效 CLINIC_OWNER 總數（activeOwnerCount） (update_clinic_policies_use_case.py:L64–67) [01_03/D-06] [PRD 01 §4.2]
   ├─ 🟣 複用｜[UseCase] 取值：同交易內跨 Boundary 查詢已綁員工卡之有效負責人人數（供 E4 檢核） (update_clinic_policies_use_case.py:L68–71) [共用: StaffQueryService.count_active_badged_owners] [01_03/D-06] [PRD 01 E4]
   ├─ 🟢 新增｜[UseCase] 呼叫 ClinicCommandService.validate_and_update_policies 執行 E3/E4 檢核並更新政策 (update_clinic_policies_use_case.py:L74–84) [01_03/D-06] [PRD 01 §4.2][PRD 01 E4]
   │  ├─ 🟢 新增｜[Service] 驗證：Service 層二次檢核 E3（帳密與員工卡不可同時關閉 → 400 AT_LEAST_ONE_LOGIN_METHOD_REQUIRED） (clinic_command_service.py:L354–359) [PRD 01 E3]
   │  ├─ 🟢 新增｜[Service] 驗證：驗證 E4：若關閉帳密登入且已綁卡有效負責人 < 1 → 400 OWNER_BADGE_REQUIRED_BEFORE_DISABLE_PASSWORD (clinic_command_service.py:L362–367) [01_03/D-06] [PRD 01 E4]
   │  ├─ 🟢 新增｜[Service] 取值驗證：依 clinic_id 讀取診所主檔（查無拋 404 RESOURCE_NOT_FOUND） (clinic_command_service.py:L369–375) ⚠️ 缺少依據
   │  └─ 🟢 新增｜[Service] 留存 before_data，更新 clinics 登入政策欄位、產出 after_data 並組裝政策快照回傳 (clinic_command_service.py:L377–397) [01_03/D-14] [PRD 01 §4.2]
   ├─ 🟣 複用｜[UseCase] 同交易寫入高敏感 CLINIC_POLICY_UPDATED 安全稽核（僅負責人可查） (update_clinic_policies_use_case.py:L87–101) [共用: WriteAuditLogUseCase] [01_03/D-14][01_02/D-16]
   └─ 🟢 新增｜[UseCase] 提交交易（原子釋放行鎖）並回傳 200 最新 ClinicPoliciesResponseDto（camelCase） (update_clinic_policies_use_case.py:L104–110) [01_03/D-06][01_01/D-06]
```

### 21｜GET /api/v1/staff/permission-catalog — 取得 Hybrid RBAC 權限目錄與角色預設映射（🟢 新增｜✅ `01_03` 實作核實）
- **操作位置**：診所負責人或管理員開啟 `/staff` 員工表單（`PermissionMatrixEditor.tsx`）載入權限目錄
- **真實入口**：`GET /api/v1/staff/permission-catalog`（`modules/staff/controllers/staff_controller.py` → `get_permission_catalog_query_use_case.py` → `StaffQueryService`）
- **輸入／回傳摘要**：無請求參數；回傳 `200 PermissionCatalogResponseDto`（5 大模組 24 項權限元資料與 6 角色預設權限映射）。
- **快取／外部副作用**：純記憶體靜態權威目錄查詢，無 DB 寫入副作用。
- **統計與依據**：執行節點 `4` 個｜✅ 全數有依據且已審核

```text
操作位置：負責人或管理員開啟 /staff 員工表單載入權限目錄
├─ 🟣 複用｜[Middleware] 取值：讀取或生成請求 Trace ID 並寫入回應 X-Trace-Id (trace_id.py:L48–66) [共用: TraceIdMiddleware] [01_01/D-03]
├─ 🟣 複用｜[Guard] 取值驗證：權限守門（STAFF_MANAGE_GENERAL 或 STAFF_MANAGE_ALL 任一即可） (guards.py:L101–120) [共用: require_permissions] [01_02/D-06][01_03/D-08]
└─ 🟢 新增｜[Controller] GET /api/v1/staff/permission-catalog [staff]（轉交 UseCase） (staff_controller.py:L76–82) [01_03/D-08][01_03/D-07]
   └─ 🟢 新增｜[UseCase] 取值：讀取單一權威 PermissionCatalog（5 大模組 24 項權限與 6 角色預設映射，含 🔒 / ⚖️ 標記）並回傳 200 (get_permission_catalog_query_use_case.py:L13) [01_03/D-08][01_03/D-07][01_01/D-06]
```

### 22｜GET /api/v1/staff — 分頁搜尋本診所員工清單（🟢 新增｜✅ `01_03` 實作核實）
- **操作位置**：診所負責人或管理員開啟 `/staff`（`apps/web/src/features/staff/pages/StaffManagementPage.tsx`）檢視與篩選員工清單
- **真實入口**：`GET /api/v1/staff`（`modules/staff/controllers/staff_controller.py` → `list_staff_query_use_case.py` → `StaffQueryService`）
- **輸入／回傳摘要**：Query `{ keyword?, role?, isActive?, hasBoundBadge?, page=1, pageSize=20 }` → `200 StaffListResponseDto`。
- **快取／外部副作用**：唯讀查詢 PostgreSQL（批次載入防 N+1），無寫入副作用。
- **統計與依據**：執行節點 `7` 個｜⚠️ 缺少依據 1 處

```text
操作位置：負責人或管理員開啟 /staff 檢視與篩選員工清單
├─ 🟣 複用｜[Middleware] 取值：讀取或生成請求 Trace ID 並寫入回應 X-Trace-Id (trace_id.py:L48–66) [共用: TraceIdMiddleware] [01_01/D-03]
├─ 🟣 複用｜[Guard] 取值驗證：權限守門（STAFF_MANAGE_GENERAL 或 STAFF_MANAGE_ALL 任一即可） (guards.py:L101–120) [共用: require_permissions] [01_02/D-06] [PRD 01 §2]
└─ 🟢 新增｜[Controller] 驗證：GET /api/v1/staff（驗證 keyword、role、isActive、hasBoundBadge 與 page/pageSize 分頁參數，轉交 UseCase） (staff_controller.py:L90–108) [01_03/D-10][01_01/D-07] [PRD 01 §2][PRD 01 §4.4]
   ├─ 🟢 新增｜[UseCase] 驗證：UseCase 層防衛性檢查 auth_context.clinic_id 不可為 None（缺漏拋 403 FORBIDDEN） (list_staff_query_use_case.py:L26–31) ⚠️ 缺少依據
   └─ 🟢 新增｜[UseCase] 取值：依診所隔離與篩選分頁條件呼叫 StaffQueryService.list_staff (list_staff_query_use_case.py:L34–43) [01_03/D-10]
      ├─ 🟢 新增｜[Service] 取值：唯讀分頁查詢本診所 CLINIC 帳號，並批次載入角色、綁卡末 4 碼與個人覆寫計數（防 N+1） (staff_query_service.py:L461–476) [01_03/D-07][01_02/D-05]
      └─ 🟢 新增｜[Service] 逐筆判定 isClinicOwner 與 canManage（E2 唯讀保護），回傳 200 StaffListResponseDto (staff_query_service.py:L478–505) [01_03/D-10][01_01/D-06] [PRD 01 E2]
```

### 23｜GET /api/v1/staff/{userId} — 取得單一員工完整詳情（含覆寫與生效權限）（🟢 新增｜✅ `01_03` 實作核實）
- **操作位置**：診所負責人或管理員於 `/staff` 點擊員工開啟詳情／編輯抽屜（`StaffFormDialog.tsx`）或卡片管理彈窗（`StaffBadgeDialog.tsx`）
- **真實入口**：`GET /api/v1/staff/{userId}`（`modules/staff/controllers/staff_controller.py` → `get_staff_detail_query_use_case.py` → `StaffQueryService`）
- **輸入／回傳摘要**：Path `userId` → `200 StaffDetailResponseDto`（基本＋6 擴充欄、角色、覆寫、生效權限、綁卡末 4 碼、`hasPasswordSet`、`canManage`、`canEditPermissions`）。
- **快取／外部副作用**：唯讀查詢 PostgreSQL，無寫入副作用。
- **統計與依據**：執行節點 `8` 個｜⚠️ 缺少依據 2 處

```text
操作位置：負責人或管理員於 /staff 點開指定員工詳情／編輯表單
├─ 🟣 複用｜[Middleware] 取值：讀取或生成請求 Trace ID 並寫入回應 X-Trace-Id (trace_id.py:L48–66) [共用: TraceIdMiddleware] [01_01/D-03]
├─ 🟣 複用｜[Guard] 取值驗證：權限守門（STAFF_MANAGE_GENERAL 或 STAFF_MANAGE_ALL 任一即可） (guards.py:L101–120) [共用: require_permissions] [01_02/D-06]
└─ 🟢 新增｜[Controller] GET /api/v1/staff/{userId} [staff]（轉交 GetStaffDetailQueryUseCase） (staff_controller.py:L116–121) [01_03/D-07][01_03/D-10] [PRD 01 §4.1 C][PRD 01 §4.4]
   ├─ 🟢 新增｜[UseCase] 驗證：UseCase 層防衛性檢查 auth_context.clinic_id 不可為 None（缺漏拋 403 FORBIDDEN） (get_staff_detail_query_use_case.py:L22–27) ⚠️ 缺少依據
   └─ 🟢 新增｜[UseCase] 取值：依 clinic_id ＋ user_id 呼叫 StaffQueryService.get_staff_detail (get_staff_detail_query_use_case.py:L30–34) [01_03/D-07][01_03/D-10]
      ├─ 🟢 新增｜[Service] 取值驗證：依 clinic_id ＋ user_id 嚴格查詢本診所 CLINIC 帳號（跨診所、PLATFORM 或查無回 404 RESOURCE_NOT_FOUND） (staff_query_service.py:L539–547) ⚠️ 缺少依據
      ├─ 🟢 新增｜[Service] 取值：載入角色、個人權限覆寫與最新綁卡末 4 碼提示 (staff_query_service.py:L548–552) [01_03/D-07][01_02/D-05]
      └─ 🟢 新增｜[Service] 解析 roleDefaultPermissions／effectivePermissions，判定 canManage（E2）與 canEditPermissions，回傳 200 StaffDetailResponseDto (staff_query_service.py:L553–559) [01_03/D-10][01_03/D-01][01_03/D-07][01_01/D-06]
```

### 24｜POST /api/v1/staff — 建立員工帳號（動態欄位＋選配現場綁卡＋Hybrid RBAC 覆寫）（🟢 新增｜✅ `01_03` 實作核實）
- **操作位置**：診所負責人或管理員於 `/staff`「新增員工」表單（`StaffFormDialog.tsx`）送出
- **真實入口**：`POST /api/v1/staff`（`modules/staff/controllers/staff_controller.py` → `create_staff_use_case.py` → `ClinicQueryService` / `StaffCommandService` / `WriteAuditLogUseCase`）
- **輸入／回傳摘要**：`CreateStaffRequestDto` → `201 CreateStaffResponseDto`（含 `staff` 詳情與帳密模式僅顯示一次之 `temporaryPassword`）。
- **快取／外部副作用**：單一 PostgreSQL 交易寫入 `users`、`user_roles`、選配 `user_permission_overrides` 與 `user_credentials`，並同交易寫入 `STAFF_CREATED`（及對應綁卡／權限稽核）。
- **統計與依據**：執行節點 `20` 個｜⚠️ 缺少依據 2 處

```text
操作位置：負責人或管理員於 /staff 送出建立新員工表單
├─ 🟣 複用｜[Middleware] 取值：讀取或生成請求 Trace ID 並寫入回應 X-Trace-Id (trace_id.py:L48–66) [共用: TraceIdMiddleware] [01_01/D-03]
├─ 🟣 複用｜[Middleware] 驗證：CSRF 自訂 Header（X-Requested-With: MedHub，缺漏回 403） (csrf_header.py:L37–55) [共用: CsrfHeaderMiddleware] [01_02/D-04]
├─ 🟣 複用｜[Guard] 取值驗證：權限守門（STAFF_MANAGE_GENERAL 或 STAFF_MANAGE_ALL 任一即可） (guards.py:L101–120) [共用: require_permissions] [01_02/D-06]
└─ 🟢 新增｜[Controller] POST /api/v1/staff [staff]（轉交 CreateStaffUseCase） (staff_controller.py:L130–135) [01_03/D-07][01_03/D-09][01_03/D-11] [PRD 01 §4.1 C][PRD 01 §4.3]
   ├─ 🟢 新增｜[UseCase] 驗證：UseCase 層防衛性檢查 auth_context.clinic_id 不可為 None（缺漏拋 403 FORBIDDEN） (create_staff_use_case.py:L49–54) ⚠️ 缺少依據
   ├─ 🟢 新增｜[UseCase] 驗證：驗證 E2 ＆ 防提權：無 STAFF_MANAGE_ALL 禁指派 CLINIC_OWNER、禁傳非空 permissionOverrides（403）；有權者驗合法診所權限 (create_staff_use_case.py:L57–63) [01_03/D-09] [PRD 01 §2][PRD 01 E2]
   ├─ 🟢 新增｜[UseCase] 標準化員工 6 項預置擴充欄位（trim 與長度上限，執照字號不卡過嚴正則） (create_staff_use_case.py:L66–73) [01_03/D-01][01_03/D-02] [PRD 01 §4.1 C]
   ├─ 🟢 新增｜[UseCase] 取值驗證：跨 Boundary 讀取本診所主檔以取得 allow_password_login（查無拋 404 RESOURCE_NOT_FOUND） (create_staff_use_case.py:L74–80) ⚠️ 缺少依據
   ├─ 🟣 複用｜[UseCase] 取值驗證：依員工端 6 欄規則檢核可見且必填欄（含 medical_license_number 依 roles ∩ required_roles；管藥永選填） (create_staff_use_case.py:L81–86) [共用: ClinicQueryService.get_field_settings] [01_03/D-05][01_03/D-02] [PRD 01 §4.1 C]
   ├─ 🟣 複用｜[UseCase] 密碼分支：帳密開啟 → 產 12 碼臨時密碼＋Argon2id 雜湊（must_change_password=True）；僅卡模式 → password_hash=None (create_staff_use_case.py:L89–95) [共用: PasswordHasher] [01_02/D-02][01_02/D-17] [PRD 01 §4.3]
   ├─ 🟣 複用｜[UseCase] 若帶選配 badgeCode：trim 驗 >=4 碼，計算 HMAC-SHA256 與 display_hint（****末4碼） (create_staff_use_case.py:L98–103) [共用: CredentialHasher] [01_03/D-11][01_02/D-05]
   ├─ 🟢 新增｜[UseCase] 開啟單一 UnitOfWork 交易，呼叫 StaffCommandService.create_staff 驗重與寫入 (create_staff_use_case.py:L107–119) [01_03/D-11][01_03/D-01][01_01/D-12]
   │  ├─ 🟢 新增｜[Service] 驗證：Email 小寫正規化並檢核 display_name 去空白不可為空（否則 400 VALIDATION_ERROR） (staff_command_service.py:L441–448) [01_02/D-19][01_01/D-07] [PRD 01 §4.1 C]
   │  ├─ 🟢 新增｜[Service] 驗證：驗證 E10：小寫 Email 診所內唯一（含已停用，撞重 409 EMAIL_ALREADY_EXISTS） (staff_command_service.py:L451–459) [01_02/D-07] [PRD 01 E10]
   │  ├─ 🟢 新增｜[Service] 驗證：若帶 badgeCode 驗證 E8：卡號雜湊全診所唯一（撞重 409 BADGE_ALREADY_BOUND） (staff_command_service.py:L462–474) [01_03/D-11][01_02/D-05] [PRD 01 E8]
   │  ├─ 🟢 新增｜[Service] 寫入 users（含 6 預置擴充欄）、user_roles、選配 user_permission_overrides 與 user_credentials (staff_command_service.py:L476–524) [01_03/D-01][01_03/D-07][01_03/D-11]
   │  └─ 🟢 新增｜[Service] 組裝 StaffDetailResponseDto 與稽核 after_data 快照回傳 CreateStaffResult (staff_command_service.py:L526–543) [01_03/D-14][01_01/D-06]
   ├─ 🟣 複用｜[UseCase] 同交易寫入 STAFF_CREATED 安全稽核（含建檔快照，絕不記臨時密碼或原卡號） (create_staff_use_case.py:L121–134) [共用: WriteAuditLogUseCase] [01_03/D-14][01_02/D-16]
   ├─ 🟣 複用｜[UseCase] 同交易條件補記附加稽核：若有現場綁卡寫 STAFF_BADGE_BOUND（僅記 displayHint）；若有個人覆寫寫 STAFF_PERMISSIONS_UPDATED (create_staff_use_case.py:L136–168) [共用: WriteAuditLogUseCase] [01_03/D-14][01_03/D-13][01_03/D-07]
   └─ 🟢 新增｜[UseCase] 提交交易並回傳 201 CreateStaffResponseDto（含僅顯示一次之 temporaryPassword） (create_staff_use_case.py:L171–174) [01_01/D-06] [PRD 01 §4.3]
```

### 25｜PATCH /api/v1/staff/{userId} — 編輯員工資料、角色與個人權限覆寫（🟢 新增｜✅ `01_03` 實作核實）
- **操作位置**：診所負責人或管理員於 `/staff` 編輯指定員工抽屜（`StaffFormDialog.tsx`）送出儲存
- **真實入口**：`PATCH /api/v1/staff/{userId}`（`modules/staff/controllers/staff_controller.py` → `update_staff_use_case.py` → `LockClinicUseCase` / `StaffCommandService` / `ClinicQueryService` / `WriteAuditLogUseCase`）
- **輸入／回傳摘要**：`UpdateStaffRequestDto` → `200 StaffDetailResponseDto`（新角色與個人權限覆寫下次請求 0 秒生效）。
- **快取／外部副作用**：交易首句即以 `FOR UPDATE` 序列化行鎖更新 `users` / `user_roles` / `user_permission_overrides`，並依實際差異同交易寫入對應稽核事件。
- **統計與依據**：執行節點 `19` 個｜⚠️ 缺少依據 2 處

```text
操作位置：負責人或管理員於 /staff 送出編輯員工資料／角色／權限覆寫
├─ 🟣 複用｜[Middleware] 取值：讀取或生成請求 Trace ID 並寫入回應 X-Trace-Id (trace_id.py:L48–66) [共用: TraceIdMiddleware] [01_01/D-03]
├─ 🟣 複用｜[Middleware] 驗證：CSRF 自訂 Header（X-Requested-With: MedHub，缺漏回 403） (csrf_header.py:L37–55) [共用: CsrfHeaderMiddleware] [01_02/D-04]
├─ 🟣 複用｜[Guard] 取值驗證：權限守門（STAFF_MANAGE_GENERAL 或 STAFF_MANAGE_ALL 任一即可） (guards.py:L101–120) [共用: require_permissions] [01_02/D-06]
└─ 🟢 新增｜[Controller] PATCH /api/v1/staff/{userId} [staff]（轉交 UpdateStaffUseCase） (staff_controller.py:L143–149) [01_03/D-06][01_03/D-07][01_03/D-09][01_03/D-12] [PRD 01 §2][PRD 01 E1][PRD 01 E2][PRD 01 E5][PRD 01 E10]
   ├─ 🟢 新增｜[UseCase] 驗證：UseCase 層防衛性檢查 auth_context.clinic_id 不可為 None（缺漏拋 403 FORBIDDEN） (update_staff_use_case.py:L49–54) ⚠️ 缺少依據
   ├─ 🟢 新增｜[UseCase] 標準化員工 6 項預置擴充欄位（trim 與長度上限，執照字號不卡過嚴正則） (update_staff_use_case.py:L56–63) [01_03/D-01][01_03/D-02] [PRD 01 §4.1 C]
   ├─ 🟣 複用｜[UseCase] 開啟交易首句無條件呼叫 LockClinicUseCase（SELECT clinics FOR UPDATE）鎖定診所並讀取最新登入政策 (update_staff_use_case.py:L67–70) [共用: LockClinicUseCase] [01_03/D-06][01_03/D-03]
   ├─ 🟢 新增｜[UseCase] 呼叫 StaffCommandService.update_staff 執行權限防線、防鎖死驗證與資料更新 (update_staff_use_case.py:L73–82) [01_03/D-09][01_03/D-06]
   │  ├─ 🟢 新增｜[Service] 取值驗證：依 clinic_id ＋ user_id 讀取目標員工（跨診所、PLATFORM 或查無拋 404 RESOURCE_NOT_FOUND） (staff_command_service.py:L614–622) ⚠️ 缺少依據
   │  ├─ 🟢 新增｜[Service] 取值：載入目標既有角色、個人覆寫與綁卡狀態，計算 was_owner／will_be_owner 與操作者權限旗標 (staff_command_service.py:L624–639) [01_03/D-07][01_03/D-10]
   │  ├─ 🟢 新增｜[Service] 驗證：驗證 E2 ＆ 防提權（無 STAFF_MANAGE_ALL 禁編輯負責人、禁賦予 CLINIC_OWNER、禁動 permissionOverrides → 403）並檢核正規化覆寫項目 (staff_command_service.py:L642–655) [01_03/D-09][01_03/D-10] [PRD 01 E2]
   │  ├─ 🟢 新增｜[Service] 驗證：驗證防手滑自鎖：禁拔自己原有 CLINIC_OWNER/ADMIN 角色（400）及對自己 DENY 4 項核心鎖定權（400） (staff_command_service.py:L658–673) [01_03/D-09][01_03/D-12]
   │  ├─ 🟢 新增｜[Service] 驗證：驗證 E1（至少留 1 位具完整 4 項核心管理權之有效負責人 → 400）與 E5 擴大防護（僅卡模式至少留 1 位已綁卡負責人 → 400） (staff_command_service.py:L676–706) [01_03/D-06][01_03/D-09] [PRD 01 E1][PRD 01 E5]
   │  ├─ 🟢 新增｜[Service] 驗證：檢核 display_name 非空（400）與 E10 小寫 Email 診所內唯一（含已停用，撞重 409 EMAIL_ALREADY_EXISTS） (staff_command_service.py:L709–726) [01_02/D-19][01_01/D-07] [PRD 01 §4.1 C][PRD 01 E10]
   │  ├─ 🟢 新增｜[Service] 留存 before_data，更新 users 主檔並依實際異動覆寫 user_roles 與 user_permission_overrides (staff_command_service.py:L728–766) [01_03/D-07][01_03/D-01][01_03/D-14]
   │  └─ 🟢 新增｜[Service] 組裝最新 StaffDetailResponseDto 與三區塊異動 diff 回傳 UpdateStaffResult (staff_command_service.py:L768–787) [01_03/D-14][01_01/D-06]
   ├─ 🟣 複用｜[UseCase] 驗證：同交易依現行員工端欄位規則檢核新資料與新角色（缺漏拋 400 自動回滾，且權限 403 優先於 400） (update_staff_use_case.py:L85–91) [共用: ClinicQueryService.get_field_settings] [01_03/D-05][01_03/D-02]
   ├─ 🟣 複用｜[UseCase] 同交易依實際差異分項寫入 STAFF_UPDATED / STAFF_ROLES_UPDATED / STAFF_PERMISSIONS_UPDATED 稽核（無異動不寫空紀錄） (update_staff_use_case.py:L94–143) [共用: WriteAuditLogUseCase] [01_03/D-14][01_02/D-16]
   └─ 🟢 新增｜[UseCase] 提交交易並回傳 200 最新 StaffDetailResponseDto（下次請求 0 秒套用新權限） (update_staff_use_case.py:L146) [01_03/D-07][01_01/D-06]
```

### 26｜POST /api/v1/staff/{userId}/deactivate — 停用員工帳號（即時撤銷 Session＋清空綁卡）（🟢 新增｜✅ `01_03` 實作核實）
- **操作位置**：診所負責人或管理員於 `/staff`（`StaffManagementPage.tsx`）點擊「停用」動作按鈕
- **真實入口**：`POST /api/v1/staff/{userId}/deactivate`（`modules/staff/controllers/staff_controller.py` → `deactivate_staff_use_case.py` → `LockClinicUseCase` / `StaffCommandService` / `WriteAuditLogUseCase` / `RevokeAllUserSessionsUseCase`）
- **輸入／回傳摘要**：Path `userId` → `200 StaffDetailResponseDto`。
- **快取／外部副作用**：於 `FOR UPDATE` 序列化交易內設 `is_active=False`（禁硬刪）、物理清空 `user_credentials`（實體卡可立即回收）、寫入稽核；提交後 0 秒撤銷該帳號全部裝置 Redis Session。
- **統計與依據**：執行節點 `14` 個｜⚠️ 缺少依據 3 處

```text
操作位置：負責人或管理員於 /staff 點擊停用指定員工帳號
├─ 🟣 複用｜[Middleware] 取值：讀取或生成請求 Trace ID 並寫入回應 X-Trace-Id (trace_id.py:L48–66) [共用: TraceIdMiddleware] [01_01/D-03]
├─ 🟣 複用｜[Middleware] 驗證：CSRF 自訂 Header（X-Requested-With: MedHub，缺漏回 403） (csrf_header.py:L37–55) [共用: CsrfHeaderMiddleware] [01_02/D-04]
├─ 🟣 複用｜[Guard] 取值驗證：權限守門（STAFF_MANAGE_GENERAL 或 STAFF_MANAGE_ALL 任一即可） (guards.py:L101–120) [共用: require_permissions] [01_02/D-06]
└─ 🟢 新增｜[Controller] POST /api/v1/staff/{userId}/deactivate [staff]（轉交 DeactivateStaffUseCase） (staff_controller.py:L157–162) [01_03/D-06][01_03/D-12][01_03/D-13] [PRD 01 §4.4][PRD 01 E1][PRD 01 E2][PRD 01 E5]
   ├─ 🟢 新增｜[UseCase] 驗證：UseCase 層防衛性檢查 auth_context.clinic_id 不可為 None（缺漏拋 403 FORBIDDEN） (deactivate_staff_use_case.py:L43–48) ⚠️ 缺少依據
   ├─ 🟣 複用｜[UseCase] 開啟交易首句無條件呼叫 LockClinicUseCase（SELECT clinics FOR UPDATE）鎖定診所並讀取最新登入政策 (deactivate_staff_use_case.py:L52–55) [共用: LockClinicUseCase] [01_03/D-06][01_03/D-03]
   ├─ 🟢 新增｜[UseCase] 呼叫 StaffCommandService.deactivate_staff 驗證防線、停用帳號並物理清空綁卡 (deactivate_staff_use_case.py:L58–65) [01_03/D-12][01_03/D-13]
   │  ├─ 🟢 新增｜[Service] 取值驗證：依 clinic_id ＋ user_id 讀取目標員工（跨診所、PLATFORM 或查無拋 404 RESOURCE_NOT_FOUND） (staff_command_service.py:L800–808) ⚠️ 缺少依據
   │  ├─ 🟢 新增｜[Service] 驗證：驗證防自鎖（禁停用自己 → 400 CANNOT_DEACTIVATE_SELF）與 E2（管理員禁動負責人 → 403） (staff_command_service.py:L810–824) [01_03/D-12][01_03/D-10] [PRD 01 E2]
   │  ├─ 🟢 新增｜[Service] 驗證：確認目標尚未停用（重複停用拋 400 STAFF_ALREADY_INACTIVE） (staff_command_service.py:L826–831) ⚠️ 缺少依據
   │  ├─ 🟢 新增｜[Service] 驗證：查既有綁卡；若目標具 CLINIC_OWNER，驗證 E1（有效負責人底線 → 400）與 E5 擴大防護（僅卡模式最後已綁卡負責人 → 400） (staff_command_service.py:L833–862) [01_03/D-06] [PRD 01 E1][PRD 01 E5]
   │  └─ 🟢 新增｜[Service] 寫入 is_active=False（嚴禁硬刪除）、物理刪除該帳號所有 user_credentials（實體卡立即可回收）並組裝回傳結果 (staff_command_service.py:L864–880) [01_03/D-13] [PRD 01 §4.3][PRD 01 §4.4]
   ├─ 🟣 複用｜[UseCase] 同交易寫入 STAFF_DEACTIVATED 稽核；若原已綁卡同步補記 STAFF_BADGE_UNBOUND (deactivate_staff_use_case.py:L68–100) [共用: WriteAuditLogUseCase] [01_03/D-14][01_02/D-16]
   └─ 🟣 複用｜[UseCase] 交易提交後 0 秒批次清空該帳號所有裝置 Redis Session，並回傳 200 StaffDetailResponseDto (deactivate_staff_use_case.py:L103–104) [共用: RevokeAllUserSessionsUseCase] [01_02/D-24][01_03/D-03][01_01/D-06] [PRD 01 §4.4]
```

### 27｜POST /api/v1/staff/{userId}/reactivate — 重新啟用已停用帳號（🟢 新增｜✅ `01_03` 實作核實）
- **操作位置**：診所負責人或管理員於 `/staff`（`StaffManagementPage.tsx`）對已停用帳號點擊「重新啟用」
- **真實入口**：`POST /api/v1/staff/{userId}/reactivate`（`modules/staff/controllers/staff_controller.py` → `reactivate_staff_use_case.py` → `StaffCommandService` / `WriteAuditLogUseCase`）
- **輸入／回傳摘要**：Path `userId` → `200 StaffDetailResponseDto`。
- **快取／外部副作用**：設 `is_active=True`（維持未綁卡須重綁）並同交易寫入 `STAFF_REACTIVATED` 稽核。
- **統計與依據**：執行節點 `12` 個｜⚠️ 缺少依據 3 處

```text
操作位置：負責人或管理員於 /staff 點擊重新啟用已停用員工
├─ 🟣 複用｜[Middleware] 取值：讀取或生成請求 Trace ID 並寫入回應 X-Trace-Id (trace_id.py:L48–66) [共用: TraceIdMiddleware] [01_01/D-03]
├─ 🟣 複用｜[Middleware] 驗證：CSRF 自訂 Header（X-Requested-With: MedHub，缺漏回 403） (csrf_header.py:L37–55) [共用: CsrfHeaderMiddleware] [01_02/D-04]
├─ 🟣 複用｜[Guard] 取值驗證：權限守門（STAFF_MANAGE_GENERAL 或 STAFF_MANAGE_ALL） (guards.py:L101–120) [共用: require_permissions] [01_02/D-06]
└─ 🟢 新增｜[Controller] POST /api/v1/staff/{userId}/reactivate [staff]（轉交 ReactivateStaffUseCase） (staff_controller.py:L170–175) [PRD 01 §4.3][PRD 01 §4.4][PRD 01 E2]
   ├─ 🟢 新增｜[UseCase] 驗證：UseCase 層防衛性檢查 auth_context.clinic_id 不可為 None（缺漏拋 403 FORBIDDEN） (reactivate_staff_use_case.py:L35–40) ⚠️ 缺少依據
   ├─ 🟢 新增｜[UseCase] 開啟交易，呼叫 StaffCommandService.reactivate_staff (reactivate_staff_use_case.py:L44–49) [01_03/D-10][01_03/D-13][01_01/D-12]
   │  ├─ 🟢 新增｜[Service] 取值驗證：依 clinic_id ＋ user_id 讀取目標員工（跨診所、PLATFORM 或查無拋 404 RESOURCE_NOT_FOUND） (staff_command_service.py:L891–899) ⚠️ 缺少依據
   │  ├─ 🟢 新增｜[Service] 驗證：驗證 E2 權限防線（管理員不可復用 CLINIC_OWNER → 403） (staff_command_service.py:L901–908) [01_03/D-10] [PRD 01 E2]
   │  ├─ 🟢 新增｜[Service] 驗證：確認目標目前確為停用狀態（已啟用重複復用拋 400 STAFF_ALREADY_ACTIVE） (staff_command_service.py:L910–915) ⚠️ 缺少依據
   │  └─ 🟢 新增｜[Service] 更新 is_active=True（原停用已清空之員工卡維持未綁定，須重新現場綁卡）並組裝回傳詳情 (staff_command_service.py:L917–929) [01_03/D-13] [PRD 01 §4.3]
   ├─ 🟣 複用｜[UseCase] 同交易寫入 STAFF_REACTIVATED 安全稽核 (reactivate_staff_use_case.py:L52–66) [共用: WriteAuditLogUseCase] [01_03/D-14][01_02/D-16]
   └─ 🟢 新增｜[UseCase] 提交交易並回傳 200 StaffDetailResponseDto（camelCase） (reactivate_staff_use_case.py:L69) [01_01/D-06]
```

### 28｜POST /api/v1/staff/{userId}/reset-password — 重設員工一次性臨時密碼（🟢 新增｜✅ `01_03` 實作核實）
- **操作位置**：診所負責人或管理員於 `/staff`（`StaffManagementPage.tsx`）點擊「重設密碼」
- **真實入口**：`POST /api/v1/staff/{userId}/reset-password`（`modules/staff/controllers/staff_controller.py` → `reset_staff_password_use_case.py` → `StaffCommandService` / `WriteAuditLogUseCase` / `RevokeAllUserSessionsUseCase`）
- **輸入／回傳摘要**：Path `userId` → `200 ResetStaffPasswordResponseDto`（`userId`、僅此一次顯示之 `temporaryPassword`、`revokedSessionCount`）。
- **快取／外部副作用**：更新 `password_hash` 與 `must_change_password=True` 並寫入 `STAFF_PASSWORD_RESET`；交易提交後 0 秒撤銷該帳號全部舊裝置 Redis Session。
- **統計與依據**：執行節點 `13` 個｜⚠️ 缺少依據 3 處

```text
操作位置：負責人或管理員於 /staff 點擊重設員工臨時密碼
├─ 🟣 複用｜[Middleware] 取值：讀取或生成請求 Trace ID 並寫入回應 X-Trace-Id (trace_id.py:L48–66) [共用: TraceIdMiddleware] [01_01/D-03]
├─ 🟣 複用｜[Middleware] 驗證：CSRF 自訂 Header（X-Requested-With: MedHub，缺漏回 403） (csrf_header.py:L37–55) [共用: CsrfHeaderMiddleware] [01_02/D-04]
├─ 🟣 複用｜[Guard] 取值驗證：權限守門（STAFF_MANAGE_GENERAL 或 STAFF_MANAGE_ALL） (guards.py:L101–120) [共用: require_permissions] [01_02/D-06]
└─ 🟢 新增｜[Controller] POST /api/v1/staff/{userId}/reset-password [staff]（轉交 ResetStaffPasswordUseCase） (staff_controller.py:L183–188) [01_03/D-11][01_03/D-12] [PRD 01 §4.3][PRD 01 E2][PRD 01 E9]
   ├─ 🟢 新增｜[UseCase] 驗證：UseCase 層防衛性檢查 auth_context.clinic_id 不可為 None（缺漏拋 403 FORBIDDEN） (reset_staff_password_use_case.py:L43–48) ⚠️ 缺少依據
   ├─ 🟣 複用｜[UseCase] 不限制診所登入模式（僅卡模式亦開放預發）：生成 12 碼臨時密碼並以 Argon2id 非阻塞雜湊 (reset_staff_password_use_case.py:L51–52) [共用: PasswordHasher] [01_03/D-11][01_02/D-02][01_02/D-17]
   ├─ 🟢 新增｜[UseCase] 開啟單一 UnitOfWork 交易，呼叫 StaffCommandService.validate_and_reset_staff_password (reset_staff_password_use_case.py:L56–63) [01_03/D-11][01_03/D-12][01_01/D-12]
   │  ├─ 🟢 新增｜[Service] 取值驗證：依 clinic_id ＋ user_id 讀取目標員工（跨診所、PLATFORM 或查無拋 404 RESOURCE_NOT_FOUND） (staff_command_service.py:L942–950) ⚠️ 缺少依據
   │  ├─ 🟢 新增｜[Service] 驗證：驗證防自踢（400 CANNOT_RESET_OWN_PASSWORD_HERE）與 E2（管理員禁動負責人 → 403） (staff_command_service.py:L952–966) [01_03/D-12][01_03/D-10] [PRD 01 E2]
   │  ├─ 🟢 新增｜[Service] 驗證：確認目標為有效帳號（停用帳號禁重設密碼 → 400 STAFF_INACTIVE） (staff_command_service.py:L968–973) ⚠️ 缺少依據
   │  └─ 🟢 新增｜[Service] 更新 password_hash 與 must_change_password=True 並回傳 is_owner (staff_command_service.py:L975–981) [01_03/D-11] [PRD 01 §4.3][PRD 01 E9]
   ├─ 🟣 複用｜[UseCase] 同交易寫入 STAFF_PASSWORD_RESET 安全稽核（絕不記明文密碼） (reset_staff_password_use_case.py:L66–79) [共用: WriteAuditLogUseCase] [01_03/D-14][01_02/D-16]
   └─ 🟣 複用｜[UseCase] 交易提交後 0 秒撤銷全部舊裝置 Session，回傳 200 ResetStaffPasswordResponseDto（僅顯示一次之 temporaryPassword） (reset_staff_password_use_case.py:L82–87) [共用: RevokeAllUserSessionsUseCase] [01_03/D-11][01_02/D-24][01_01/D-06]
```

### 29｜PUT /api/v1/staff/{userId}/badge — 綁定或換綁員工卡（含 E7 臨時備用卡覆蓋）（🟢 新增｜✅ `01_03` 實作核實）
- **操作位置**：診所負責人或管理員於 `/staff` 員工卡管理彈窗（`StaffBadgeDialog.tsx`）感應刷卡綁定或換綁
- **真實入口**：`PUT /api/v1/staff/{userId}/badge`（`modules/staff/controllers/staff_controller.py` → `bind_or_replace_staff_badge_use_case.py` → `StaffCommandService` / `WriteAuditLogUseCase`）
- **輸入／回傳摘要**：`{ badgeCode }` → `200 StaffDetailResponseDto`。
- **快取／外部副作用**：單一交易內驗 E8 重複卡號並原子覆蓋 `user_credentials`（滿足 E5 換綁不斷鏈），同交易寫入 `STAFF_BADGE_BOUND` 或 `STAFF_BADGE_REPLACED`。
- **統計與依據**：執行節點 `14` 個｜⚠️ 缺少依據 3 處

```text
操作位置：負責人或管理員於 /staff 員工卡管理彈窗刷入卡號綁定或換綁
├─ 🟣 複用｜[Middleware] 取值：讀取或生成請求 Trace ID 並寫入回應 X-Trace-Id (trace_id.py:L48–66) [共用: TraceIdMiddleware] [01_01/D-03]
├─ 🟣 複用｜[Middleware] 驗證：CSRF 自訂 Header（X-Requested-With: MedHub，缺漏回 403） (csrf_header.py:L37–55) [共用: CsrfHeaderMiddleware] [01_02/D-04]
├─ 🟣 複用｜[Guard] 取值驗證：權限守門（STAFF_MANAGE_GENERAL 或 STAFF_MANAGE_ALL） (guards.py:L101–120) [共用: require_permissions] [01_02/D-06]
└─ 🟢 新增｜[Controller] PUT /api/v1/staff/{userId}/badge [staff]（轉交 BindOrReplaceStaffBadgeUseCase） (staff_controller.py:L196–204) [01_03/D-13] [PRD 01 §4.3][PRD 01 E2][PRD 01 E5][PRD 01 E7][PRD 01 E8]
   ├─ 🟢 新增｜[UseCase] 驗證：UseCase 層防衛性檢查 auth_context.clinic_id 不可為 None（缺漏拋 403 FORBIDDEN） (bind_or_replace_staff_badge_use_case.py:L45–50) ⚠️ 缺少依據
   ├─ 🟣 複用｜[UseCase] 標準化卡號（trim、>=4 碼）計算 HMAC-SHA256 與 display_hint（****末4碼） (bind_or_replace_staff_badge_use_case.py:L53–55) [共用: CredentialHasher] [01_02/D-05][01_03/D-13]
   ├─ 🟢 新增｜[UseCase] 開啟單一 UnitOfWork 交易，呼叫 StaffCommandService.bind_or_replace_badge (bind_or_replace_staff_badge_use_case.py:L59–66) [01_03/D-13][01_01/D-12]
   │  ├─ 🟢 新增｜[Service] 取值驗證：依 clinic_id ＋ user_id 讀取目標員工（跨診所、PLATFORM 或查無拋 404 RESOURCE_NOT_FOUND） (staff_command_service.py:L994–1002) ⚠️ 缺少依據
   │  ├─ 🟢 新增｜[Service] 驗證：驗證 E2 權限防線（管理員禁替 CLINIC_OWNER 綁／換卡 → 403） (staff_command_service.py:L1004–1011) [01_03/D-10] [PRD 01 E2]
   │  ├─ 🟢 新增｜[Service] 驗證：確認目標為有效帳號（停用帳號禁綁卡 → 400 STAFF_INACTIVE） (staff_command_service.py:L1013–1018) ⚠️ 缺少依據
   │  ├─ 🟢 新增｜[Service] 驗證：驗證 E8 重複卡號：已綁他人 → 409 BADGE_ALREADY_BOUND；已綁自己 → 409 BADGE_ALREADY_BOUND_TO_SAME_USER (staff_command_service.py:L1021–1038) [01_03/D-13][01_02/D-05] [PRD 01 E8]
   │  └─ 🟢 新增｜[Service] 單一交易原子覆蓋（刪舊插新不斷鏈，滿足 E5/E7）並組裝回傳 BindBadgeResult (staff_command_service.py:L1040–1075) [01_03/D-13] [PRD 01 E5][PRD 01 E7]
   ├─ 🟣 複用｜[UseCase] 同交易寫入 STAFF_BADGE_BOUND（新綁）或 STAFF_BADGE_REPLACED（換綁，僅記 displayHint、禁記明文） (bind_or_replace_staff_badge_use_case.py:L69–92) [共用: WriteAuditLogUseCase] [01_03/D-13][01_03/D-14]
   └─ 🟢 新增｜[UseCase] 提交交易並回傳 200 最新 StaffDetailResponseDto（camelCase） (bind_or_replace_staff_badge_use_case.py:L95) [01_01/D-06]
```

### 30｜DELETE /api/v1/staff/{userId}/badge — 掛失／解除員工卡綁定（立即清空可回收）（🟢 新增｜✅ `01_03` 實作核實）
- **操作位置**：診所負責人或管理員於 `/staff` 員工卡管理彈窗（`StaffBadgeDialog.tsx`）點擊「掛失／解除綁定」
- **真實入口**：`DELETE /api/v1/staff/{userId}/badge`（`modules/staff/controllers/staff_controller.py` → `unbind_staff_badge_use_case.py` → `LockClinicUseCase` / `StaffCommandService` / `WriteAuditLogUseCase`）
- **輸入／回傳摘要**：Path `userId` → `200 StaffDetailResponseDto`。
- **快取／外部副作用**：交易首句即以 `FOR UPDATE` 上鎖驗 E5；物理刪除 `user_credentials`（原卡即刻失效、實體卡可立即回收重綁）並同交易寫入 `STAFF_BADGE_UNBOUND`。
- **統計與依據**：執行節點 `14` 個｜⚠️ 缺少依據 3 處

```text
操作位置：負責人或管理員於 /staff 員工卡管理彈窗點擊掛失解除綁定
├─ 🟣 複用｜[Middleware] 取值：讀取或生成請求 Trace ID 並寫入回應 X-Trace-Id (trace_id.py:L48–66) [共用: TraceIdMiddleware] [01_01/D-03]
├─ 🟣 複用｜[Middleware] 驗證：CSRF 自訂 Header（X-Requested-With: MedHub，缺漏回 403） (csrf_header.py:L37–55) [共用: CsrfHeaderMiddleware] [01_02/D-04]
├─ 🟣 複用｜[Guard] 取值驗證：權限守門（STAFF_MANAGE_GENERAL 或 STAFF_MANAGE_ALL） (guards.py:L101–120) [共用: require_permissions] [01_02/D-06]
└─ 🟢 新增｜[Controller] DELETE /api/v1/staff/{userId}/badge [staff]（轉交 UnbindStaffBadgeUseCase） (staff_controller.py:L212–217) [01_03/D-06][01_03/D-13] [PRD 01 §4.3][PRD 01 E2][PRD 01 E5]
   ├─ 🟢 新增｜[UseCase] 驗證：UseCase 層防衛性檢查 auth_context.clinic_id 不可為 None（缺漏拋 403 FORBIDDEN） (unbind_staff_badge_use_case.py:L38–43) ⚠️ 缺少依據
   ├─ 🟣 複用｜[UseCase] 開啟交易首句無條件呼叫 LockClinicUseCase（SELECT clinics FOR UPDATE）鎖定診所並讀取最新登入政策 (unbind_staff_badge_use_case.py:L47–50) [共用: LockClinicUseCase] [01_03/D-06][01_03/D-03]
   ├─ 🟢 新增｜[UseCase] 呼叫 StaffCommandService.unbind_badge 驗證防線並物理刪除綁卡 (unbind_staff_badge_use_case.py:L53–59) [01_03/D-06][01_03/D-13]
   │  ├─ 🟢 新增｜[Service] 取值驗證：依 clinic_id ＋ user_id 讀取目標員工（跨診所、PLATFORM 或查無拋 404 RESOURCE_NOT_FOUND） (staff_command_service.py:L1087–1095) ⚠️ 缺少依據
   │  ├─ 🟢 新增｜[Service] 驗證：驗證 E2 權限防線（管理員禁解綁 CLINIC_OWNER 卡片 → 403） (staff_command_service.py:L1097–1104) [01_03/D-10] [PRD 01 E2]
   │  ├─ 🟢 新增｜[Service] 取值驗證：確認目標目前確有綁定員工卡（未綁卡拋 400 BADGE_NOT_BOUND） (staff_command_service.py:L1106–1114) ⚠️ 缺少依據
   │  ├─ 🟢 新增｜[Service] 驗證：驗證 E5 防鎖死：僅員工卡模式下，有效 CLINIC_OWNER 解綁後剩餘已綁卡負責人 < 1 → 400 LAST_BADGED_OWNER_PROTECTED (staff_command_service.py:L1117–1126) [01_03/D-06] [PRD 01 E5]
   │  └─ 🟢 新增｜[Service] 物理刪除 user_credentials 該列（原卡即刻失效可回收）並組裝回傳 UnbindBadgeResult (staff_command_service.py:L1128–1145) [01_03/D-13] [PRD 01 §4.3]
   ├─ 🟣 複用｜[UseCase] 同交易寫入 STAFF_BADGE_UNBOUND 安全稽核（僅記原 displayHint） (unbind_staff_badge_use_case.py:L62–76) [共用: WriteAuditLogUseCase] [01_03/D-13][01_03/D-14]
   └─ 🟢 新增｜[UseCase] 提交交易並回傳 200 最新 StaffDetailResponseDto（camelCase） (unbind_staff_badge_use_case.py:L79) [01_01/D-06]
```

---

## 3.1 共用元件獨立邏輯樹（15 項，供主樹紫色單行引用與 HTML 右側 `🟣` 分頁對照）

### [共用: TraceIdMiddleware] TraceIdMiddleware（全鏈路請求追蹤）
- **檔案位置**：`apps/api/src/medhub_api/common/middleware/trace_id.py`（層級：`middleware`）
- **職責說明**：所有 HTTP 請求最外層 ASGI Middleware：校驗外部 X-Request-Id 或生成 req_<16hex>，寫入 contextvar 與 scope.state，並回寫回應 X-Trace-Id Header。
- **呼叫端 API（30 支）**：#01、#02、#03、#04、#05、#06、#07、#08、#09、#10、#11、#12、#13、#14、#15、#16、#17、#18、#19、#20、#21、#22、#23、#24、#25、#26、#27、#28、#29、#30

```text
├─ 🟢 新增｜[Middleware] 取值驗證：非 HTTP 協定直接透傳；HTTP 請求解析傳入 X-Request-Id（限 1~64 碼安全字元，不符則自動生成 req_<16hex>） (trace_id.py:L43–48) [01_01/D-03]
├─ 🟢 新增｜[Middleware] 寫入 contextvar 與 scope['state']（確保未預期 500 冒泡仍可取得 trace_id） (trace_id.py:L51–55) [01_01/D-03]
└─ 🟢 新增｜[Middleware] 於回應啟動前統一注入 X-Trace-Id Header，並於 finally 重置 contextvar (trace_id.py:L57–61) [01_01/D-03][01_01/D-06]
```

### [共用: CsrfHeaderMiddleware] CsrfHeaderMiddleware（自訂 Header CSRF 防護）
- **檔案位置**：`apps/api/src/medhub_api/common/middleware/csrf_header.py`（層級：`middleware`）
- **職責說明**：攔截所有針對 /api/v1/ 的非安全 HTTP 方法（POST/PUT/PATCH/DELETE），強制檢驗 X-Requested-With: MedHub 防止跨站請求偽造。
- **呼叫端 API（19 支）**：#03、#04、#06、#07、#08、#09、#10、#12、#13、#16、#18、#20、#24、#25、#26、#27、#28、#29、#30

```text
├─ 🟢 新增｜[Middleware] 驗證：非 HTTP 透傳；篩選非安全方法（POST/PUT/PATCH/DELETE）且路徑為 /api/v1/ 開頭之請求 (csrf_header.py:L30–38) [01_02/D-04]
├─ 🟢 新增｜[Middleware] 驗證：核對 Header X-Requested-With == 'MedHub'（缺漏或不符直接攔截回 403 CSRF_HEADER_MISSING） (csrf_header.py:L39–53) [01_02/D-04]
└─ 🟢 新增｜[Middleware] 通過驗證，交由下一層 ASGI 應用繼續處理 (csrf_header.py:L55) [01_02/D-04]
```

### [共用: auth/guards.py] auth/guards.py（認證守門與 E12 強制改密擋門）
- **檔案位置**：`apps/api/src/medhub_api/modules/auth/guards.py`（層級：`guard`）
- **職責說明**：FastAPI Depends 認證守門：讀取 medhub_session Cookie 並交由 VerifySessionQueryUseCase 即時驗證 Redis ＋ DB 快照與 Hybrid RBAC 權限，並於標準端點阻擋尚未改密者（E12）。
- **呼叫端 API（5 支）**：#05、#06、#07、#08、#09

```text
├─ 🟢 新增｜[Guard] 取值驗證：讀取 medhub_session Cookie 並呼叫 VerifySessionQueryUseCase 驗證工作階段 (guards.py:L46–48) [01_02/D-03][01_02/D-12]
│  ├─ 🟢 新增｜[UseCase] 驗證：檢查 Cookie 是否攜帶 session_id（無 Cookie → 401 UNAUTHORIZED） (verify_session_query_use_case.py:L25–30) [01_02/D-03]
│  ├─ 🟢 新增｜[UseCase] 取值驗證：查詢 Redis Session（不存在或已撤銷 → 401 SESSION_REVOKED） (verify_session_query_use_case.py:L33–39) [01_02/D-03]
│  ├─ 🟢 新增｜[UseCase] 取值驗證：即時查 DB 最新帳號快照（is_active、角色、個人覆寫）；若停用或不存在立即刪 Redis Session → 401 SESSION_REVOKED (verify_session_query_use_case.py:L42–54) [01_02/D-12][01_03/D-07] [PRD 01 §4.4][PRD 01 E11]
│  └─ 🟢 新增｜[UseCase] 依角色聯集＋個人 GRANT/DENY 覆寫即時解析語意化權限（DENY 壓過 ALLOW）組裝 AuthContext (verify_session_query_use_case.py:L57–75) [01_02/D-06][01_02/D-25][01_03/D-07] [PRD 01 §2]
└─ 🟢 新增｜[Guard] 驗證：標準守門（get_current_user）：若 must_change_password=True → 403 PASSWORD_CHANGE_REQUIRED（E12 白名單外一律鎖回改密頁） (guards.py:L55–61) [01_02/D-14] [PRD 01 E12]
```

### [共用: require_permissions] require_permissions（語意化 RBAC 與 Scope 守門）
- **檔案位置**：`apps/api/src/medhub_api/modules/auth/guards.py`（層級：`guard`）
- **職責說明**：依附於 auth/guards.py 認證結果之上，檢查 account_scope（PLATFORM / CLINIC 隔離）與所需語意化權限集合，不足一律回 403 FORBIDDEN。
- **呼叫端 API（20 支）**：#11、#12、#13、#14、#15、#16、#17、#18、#19、#20、#21、#22、#23、#24、#25、#26、#27、#28、#29、#30

```text
├─ 🟣 複用｜[Guard] 取值驗證：前置依附 auth/guards.py 取得已即時重算權限之 AuthContext（含 E12 保護） (guards.py:L90–96) [共用: auth/guards.py] [01_02/D-03][01_02/D-12][01_02/D-14]
├─ 🟢 新增｜[Guard] 驗證：驗證帳號 Scope 隔離（expected_scope 不符 → 403 FORBIDDEN，嚴禁平台／診所越權） (guards.py:L101–106) [01_02/D-06][01_02/D-09] [PRD 01 §2]
└─ 🟢 新增｜[Guard] 驗證：驗證所需語意化權限集合（支援 require_all 或任一滿足；不足 → 403 FORBIDDEN）並回傳 AuthContext (guards.py:L108–120) [01_02/D-06][01_03/D-07] [PRD 01 §2]
```

### [共用: VerifySessionQueryUseCase] VerifySessionQueryUseCase（0 秒即時工作階段與權限驗證）
- **檔案位置**：`apps/api/src/medhub_api/modules/auth/use_cases/queries/verify_session_query_use_case.py`（層級：`use_case`）
- **職責說明**：由認證守門呼叫之共用查詢 UseCase：驗證 Cookie → Redis Session → DB 最新帳號快照 → Hybrid RBAC 權限 0 秒重算。

```text
├─ 🟢 新增｜[UseCase] 驗證：檢查 Cookie 是否攜帶 session_id（無 Cookie → 401 UNAUTHORIZED） (verify_session_query_use_case.py:L25–30) [01_02/D-03]
├─ 🟢 新增｜[UseCase] 取值驗證：查詢 Redis Session（不存在或已撤銷 → 401 SESSION_REVOKED） (verify_session_query_use_case.py:L33–39) [01_02/D-03]
├─ 🟢 新增｜[UseCase] 取值驗證：即時查 DB 帳號快照（is_active、roles、user_permission_overrides）；已停用立即刪 Redis Session → 401 (verify_session_query_use_case.py:L42–54) [01_02/D-12][01_03/D-07] [PRD 01 §4.4][PRD 01 E11]
└─ 🟢 新增｜[UseCase] 以 PermissionResolver.resolve 合併角色聯集與 GRANT/DENY 覆寫（DENY 優先），回傳 AuthContext (verify_session_query_use_case.py:L57–75) [01_02/D-06][01_02/D-25][01_03/D-07] [PRD 01 §2]
```

### [共用: SessionCommandService] SessionCommandService（Redis Opaque Session 生命週期）
- **檔案位置**：`apps/api/src/medhub_api/modules/auth/services/commands/session_command_service.py`（層級：`service`）
- **職責說明**：auth Boundary 內部共用服務：管理高熵 256-bit Opaque Session 建立、單裝置刪除與全裝置撤銷。
- **呼叫端 API（4 支）**：#03、#04、#06、#08

```text
├─ 🟢 新增｜[Service] create_session：產生 256-bit 隨機 Opaque Token，寫入 Redis 並註冊至 user_sessions 集合（含 TTL） (session_command_service.py:L33–47) [01_02/D-03]
├─ 🟢 新增｜[Service] delete_session：刪除指定裝置之 Redis Session 並自 user_sessions 移除（不影響他裝置） (session_command_service.py:L50) [01_02/D-23][01_02/D-03]
└─ 🟢 新增｜[Service] revoke_all_user_sessions：批次清除該帳號於 user_sessions 內所有裝置 Session (session_command_service.py:L53) [01_02/D-24][01_02/D-03]
```

### [共用: CreateSessionUseCase] CreateSessionUseCase（跨 Boundary 建立 Session 薄封裝）
- **檔案位置**：`apps/api/src/medhub_api/modules/auth/use_cases/commands/create_session_use_case.py`（層級：`use_case`）
- **職責說明**：供 platform 等外部 Boundary 跨模組建立 Redis Session 之唯一合法入口（遵守 import-linter 禁止直呼 auth.services.commands 契約）。
- **呼叫端 API（1 支）**：#10

```text
└─ 🟢 新增｜[UseCase] 跨 Boundary 薄封裝呼叫 SessionCommandService.create_session (create_session_use_case.py:L13–19) [01_02/D-03][01_02/D-01]
   └─ 🟢 新增｜[Service] 產生 256-bit 高熵 Opaque Session ID 寫入 Redis 並註冊 user_sessions 集合 (session_command_service.py:L33–47) [01_02/D-03]
```

### [共用: RevokeAllUserSessionsUseCase] RevokeAllUserSessionsUseCase（0 秒全裝置批次撤銷）
- **檔案位置**：`apps/api/src/medhub_api/modules/auth/use_cases/commands/revoke_all_user_sessions_use_case.py`（層級：`use_case`）
- **職責說明**：供登出全部裝置、改密輪換、帳號停用、重設密碼與平台緊急救援共用之跨 Boundary 全裝置 0 秒強制登出入口。
- **呼叫端 API（5 支）**：#07、#08、#13、#26、#28

```text
└─ 🟢 新增｜[UseCase] 跨 Boundary 呼叫 SessionCommandService.revoke_all_user_sessions (revoke_all_user_sessions_use_case.py:L14) [01_02/D-24][01_02/D-03]
   └─ 🟢 新增｜[Service] 透過 Redis SMEMBERS ＋ Pipeline 批次 DEL 該帳號全部裝置 Session 與索引鍵（0 秒失效） (session_command_service.py:L53) [01_02/D-24][01_02/D-03]
```

### [共用: WriteAuditLogUseCase] WriteAuditLogUseCase（同交易 Append-Only 安全稽核寫入）
- **檔案位置**：`apps/api/src/medhub_api/modules/audit/use_cases/commands/write_audit_log_use_case.py`（層級：`use_case`）
- **職責說明**：全專案統一安全稽核寫入入口：支援加入呼叫方既有 UnitOfWork Transaction（SAVEPOINT）或開啟獨立交易，確保業務異動與稽核同進同退。
- **呼叫端 API（20 支）**：#03、#04、#06、#07、#08、#09、#10、#12、#13、#16、#18、#20、#24、#24、#25、#26、#27、#28、#29、#30

```text
└─ 🟢 新增｜[UseCase] 開啟交易或掛入呼叫方既有 session（SAVEPOINT）呼叫 AuditCommandService.write_log (write_audit_log_use_case.py:L26–30) [01_02/D-16][01_01/D-12]
   └─ 🟢 新增｜[Service] 自動綁定當次請求 trace_id 並僅執行 Append-Only INSERT（嚴禁 UPDATE/DELETE，絕不記密碼或原卡號） (audit_command_service.py:L19–34) [01_02/D-16][01_03/D-14] [PRD 01 §4.6]
```

### [共用: LockClinicUseCase] LockClinicUseCase（診所級 PG FOR UPDATE 排他行鎖）
- **檔案位置**：`apps/api/src/medhub_api/modules/clinic/use_cases/commands/lock_clinic_use_case.py`（層級：`use_case`）
- **職責說明**：跨 Boundary 併發防護入口：於交易首句鎖定 clinics 主檔，序列化政策開關、負責人異動、停用與解綁卡，徹底消除 TOCTOU 競態鎖死風險。
- **呼叫端 API（4 支）**：#20、#25、#26、#30

```text
└─ 🟢 新增｜[UseCase] 於呼叫方交易首句轉交 ClinicCommandService.lock_clinic_for_update (lock_clinic_use_case.py:L17–19) [01_03/D-03][01_03/D-06]
   └─ 🟢 新增｜[Service] 取值：執行 SELECT ... FROM clinics WHERE id=:clinic_id FOR UPDATE 取得排他行鎖並回傳最新已提交快照 (clinic_command_service.py:L226–239) [01_03/D-06]
```

### [共用: PasswordHasher] PasswordHasher（Argon2id 非阻塞密碼雜湊與臨時密碼）
- **檔案位置**：`apps/api/src/medhub_api/common/security/password_hasher.py`（層級：`service`）
- **職責說明**：統一密碼安全工具：提供 12 碼無混淆一次性臨時密碼生成，以及透過 asyncio.to_thread 執行之非阻塞 Argon2id 雜湊與驗證。
- **呼叫端 API（8 支）**：#03、#08、#08、#10、#12、#13、#24、#28

```text
├─ 🟢 新增｜[Service] generate_temporary_password：產生 12 碼無混淆字元（去除 0/O/1/l/I，必含大小寫與數字） (password_hasher.py:L42–53) [01_02/D-17] [PRD 01 §4.3]
├─ 🟢 新增｜[Service] hash_password：於 thread pool 非阻塞計算 Argon2id 隨機鹽雜湊（避免卡死 ASGI event loop） (password_hasher.py:L35) [01_02/D-02]
└─ 🟢 新增｜[Service] 驗證：verify_password：於 thread pool 非阻塞核對明文密碼與 Argon2id 雜湊 (password_hasher.py:L39) [01_02/D-02]
```

### [共用: CredentialHasher] CredentialHasher（員工卡 HMAC-SHA256 與末 4 碼遮罩）
- **檔案位置**：`apps/api/src/medhub_api/common/security/credential_hasher.py`（層級：`service`）
- **職責說明**：統一實體卡號安全處理器：卡號去空白標準化、以環境密鑰計算 HMAC-SHA256 雜湊落庫、並產生 ****末4碼 遮罩提示（絕不保存原始卡號）。
- **呼叫端 API（3 支）**：#04、#24、#29

```text
├─ 🟢 新增｜[Service] normalize：去除頭尾空白標準化刷卡輸入 (credential_hasher.py:L14) [01_02/D-05]
├─ 🟢 新增｜[Service] hash_code：以環境密鑰 CREDENTIAL_HASH_SECRET 計算不可逆 HMAC-SHA256 雜湊 (credential_hasher.py:L18–23) [01_02/D-05]
└─ 🟢 新增｜[Service] build_display_hint：僅截取末 4 碼產出 ****xxxx 供畫面與稽核辨識 (credential_hasher.py:L27–31) [01_02/D-05]
```

### [共用: ClinicQueryService.get_field_settings] ClinicQueryService.get_field_settings（動態表單欄位規則查詢與檢核）
- **檔案位置**：`apps/api/src/medhub_api/modules/clinic/services/queries/clinic_query_service.py`（層級：`service`）
- **職責說明**：讀取診所 10 項預置擴充欄位之顯示／必填／角色交集規則（缺漏補預設），並提供跨 Boundary 欄位必填檢核（validate_values_against_rules）。
- **呼叫端 API（5 支）**：#15、#16、#17、#24、#25

```text
├─ 🟢 新增｜[Service] 取值：查詢 clinic_field_settings 全部 10 項預置擴充欄位設定（scope=CLINIC 4 欄 ＋ STAFF 6 欄） (clinic_query_service.py:L238–244) [01_03/D-01]
├─ 🟢 新增｜[Service] 組裝 ClinicFieldSettingsResponseDto（缺漏自動補預設全顯示選填，附核心 7 欄鎖定與 requiredMode 元資料） (clinic_query_service.py:L245) [01_03/D-01][01_03/D-05]
└─ 🟢 新增｜[Service] 驗證：validate_values_against_rules：動態比對可見且必填欄（含 medical_license_number 角色交集；缺漏拋 400 REQUIRED_FIELD_MISSING） (clinic_query_service.py:L282–295) [01_03/D-05][01_03/D-02] [PRD 01 §4.1 C]
```

### [共用: StaffQueryService.verify_badge_credential] StaffQueryService.verify_badge_credential（員工卡憑證反查）
- **檔案位置**：`apps/api/src/medhub_api/modules/staff/services/queries/staff_query_service.py`（層級：`service`）
- **職責說明**：解耦設計之實體卡驗證查詢：以 HMAC-SHA256 雜湊反查有效綁定憑證與持卡人帳號、角色及個人權限覆寫（憑證表絕不反正規化角色與狀態）。
- **呼叫端 API（1 支）**：#04

```text
├─ 🟢 新增｜[Service] 取值：依 (clinic_id, STAFF_BADGE, credential_hash) 查詢有效綁定憑證列（查無回 None） (staff_query_service.py:L272–279) [01_02/D-05][01_02/D-21]
└─ 🟢 新增｜[Service] 取值驗證：反查持卡人主檔、即時載入角色與個人權限覆寫，組裝 BadgeVerificationResultDto (staff_query_service.py:L281–295) [01_02/D-05][01_03/D-07] [PRD 01 §4.3][PRD 01 E11]
```

### [共用: StaffQueryService.count_active_badged_owners] StaffQueryService.count_active_badged_owners（有效綁卡負責人人數統計）
- **檔案位置**：`apps/api/src/medhub_api/modules/staff/services/queries/staff_query_service.py`（層級：`service`）
- **職責說明**：跨 Boundary 防鎖死指標查詢：統計本診所啟用中、具 CLINIC_OWNER 角色且已綁員工卡之負責人人數，供 E4 / E5 門檻判斷。
- **呼叫端 API（2 支）**：#19、#20

```text
└─ 🟢 新增｜[Service] 取值：查詢本診所 is_active=True、具 CLINIC_OWNER 角色且具 STAFF_BADGE 憑證之負責人總數 (staff_query_service.py:L382–389) [01_03/D-03][01_03/D-06] [PRD 01 §4.2][PRD 01 E4]
```

---

## 4. Schema 變更樹

- **`01_01`（✅ 已實作核實）**：無業務資料表結構變更；僅建置 `Base.metadata` 統一約束命名規則（`ix`/`uq`/`ck`/`fk`/`pk`）與 Alembic 空白基線 `apps/api/alembic/versions/0001_init_baseline.py` `[01_01/D-13]`。
- **`01_02`（✅ 已實作核實）**：新增 Alembic Migration `apps/api/alembic/versions/0002_auth_staff_clinic_audit.py`，建立 5 張核心資料表：

```text
Migration：apps/api/alembic/versions/0002_auth_staff_clinic_audit.py
├─ 🟣 複用｜繼承 0001_init_baseline.py 與 Base.metadata 約束命名規則（ix/uq/ck/fk/pk）[01_01/D-13]
├─ 🟢 新增｜資料表 clinics（單診所主檔與登入政策開關）[01_02/D-01][01_02/D-08][01_02/D-10]
│  └─ 🟢 新增｜欄位：id(UUID PK), name, address, phone, default_locale(CHECK en/zh-TW/zh-CN), allow_password_login, allow_badge_login, created_at, updated_at [PRD 01 §4.1, §4.2]
├─ 🟢 新增｜資料表 users（平台與診所帳號主檔，嚴禁硬刪除）[01_02/D-07][PRD 01 §4.3]
│  ├─ 🟢 新增｜欄位：id(UUID PK), account_scope(CHECK PLATFORM/CLINIC), clinic_id(FK RESTRICT), email(小寫正規化), display_name, password_hash(可空 E9), must_change_password, password_rescue_expires_at(E6 24h), preferred_locale(可空 CHECK 三語), is_active, created_at, updated_at [01_02/D-07][01_02/D-15][01_02/D-19][PRD 01 §4.3, E9, E11]
│  ├─ 🟢 新增｜表級 CHECK：PLATFORM 必無 clinic_id；CLINIC 必有 clinic_id [01_02/D-07]
│  └─ 🟢 新增｜索引：uq_users_platform_email（Partial Unique）、uq_users_clinic_email（Partial Unique 含已停用 E10）、ix_users_clinic_active [01_02/D-07][PRD 01 E10]
├─ 🟢 新增｜資料表 user_roles（一人多角色關聯表）[01_02/D-01][01_02/D-06][PRD 01 §2]
│  ├─ 🟢 新增｜欄位：id(UUID PK), user_id(FK RESTRICT), role(CHECK 6角色), created_at [01_02/D-07][PRD 01 §2]
│  └─ 🟢 新增｜索引：uq_user_roles_user_id_role、ix_user_roles_user_id [01_02/D-06]
├─ 🟢 新增｜資料表 user_credentials（正規化憑證表，不反正規化角色與狀態）[01_02/D-05][PRD 01 §4.3 #3]
│  ├─ 🟢 新增｜欄位：id(UUID PK), clinic_id(FK RESTRICT), user_id(FK RESTRICT), credential_type(CHECK STAFF_BADGE 預留醫事 IC 卡), credential_hash(HMAC-SHA256), display_hint(末 4 碼), created_at [01_02/D-05][01_02/D-07]
│  └─ 🟢 新增｜索引：uq_user_credentials_clinic_type_hash（全診所防重 E8）、ix_user_credentials_user_id [01_02/D-05][PRD 01 E8]
└─ 🟢 新增｜資料表 audit_logs（唯讀不可改刪，不設 updated_at）[01_02/D-16][PRD 01 §4.6]
   ├─ 🟢 新增｜欄位：id(UUID PK), clinic_id(FK RESTRICT), actor_user_id(FK RESTRICT), actor_scope(CHECK PLATFORM/CLINIC/ANONYMOUS), actor_name_snapshot, event_type, target_type, target_id, target_is_clinic_owner, before_data(JSONB), after_data(JSONB), metadata(JSONB 預留 verificationMethod/emergencyBypass), trace_id, created_at [01_02/D-16][01_02/D-06]
   └─ 🟢 新增｜複合索引：ix_audit_logs_clinic_created_at、ix_audit_logs_clinic_event_created、ix_audit_logs_clinic_actor_created [01_02/D-31]
```

> 註：`01_02` 其餘無獨立 API 入口之純共用底座與架構選型決策（`01_02/D-01`、`D-07`、`D-08`、`D-18`、`D-25` 等）全數集中收錄於 `01_02/決策紀錄.md`（共 31/31 條皆為 `✅ 已審核`）。

- **`01_03`（✅ 已實作核實）**：新增 Alembic Migration `apps/api/alembic/versions/0003_clinic_settings_staff_rbac.py`，擴充 `clinics`／`users` 預置擴充欄位並建立 `clinic_field_settings` 與 `user_permission_overrides` 兩張新表：

```text
Migration：apps/api/alembic/versions/0003_clinic_settings_staff_rbac.py
├─ 🟣 複用｜繼承 0002_auth_staff_clinic_audit.py 與 Base.metadata 約束命名規則（ix/uq/ck/fk/pk）[01_01/D-13][01_02/D-07]
├─ 🟡 修改｜擴充資料表 clinics（新增 4 個預置擴充 nullable 欄位）[01_03/D-01][PRD 01 §4.1 B]
│  └─ 🟢 新增｜欄位：responsible_doctor_name(120)、institution_code(10, 驗 ^[A-Z0-9]{10}$)、specialty(120)、practice_license_number(100) [01_03/D-01][01_03/D-02]
├─ 🟡 修改｜擴充資料表 users（新增 6 個預置擴充 nullable 欄位）[01_03/D-01][PRD 01 §4.1 C]
│  └─ 🟢 新增｜欄位：medical_license_number(100)、controlled_drug_license_number(100)、job_title(100)、employee_code(64)、phone(50)、notes(TEXT) [01_03/D-01][01_03/D-02]
├─ 🟢 新增｜資料表 clinic_field_settings（獨立正規化欄位顯示／必填規則表）[01_03/D-01][PRD 01 §4.1]
│  ├─ 🟢 新增｜欄位：id(UUID PK)、clinic_id(FK RESTRICT)、scope(CHECK CLINIC/STAFF)、field_key(64)、is_visible(預設 true)、is_required(預設 false)、required_roles(JSONB 預設 [])、created_at、updated_at [01_03/D-01]
│  ├─ 🟢 新增｜索引與唯一：uq_clinic_field_settings_clinic_scope_key(clinic_id, scope, field_key)、ix_clinic_field_settings_clinic_scope [01_03/D-01]
│  ├─ 🟢 新增｜表級 CHECK：ck_clinic_field_settings_controlled_drug_optional（永遠鎖死管制藥品使用執照不可設必填）[01_03/D-01][PRD 01 §4.1 C]
│  ├─ 🟢 新增｜表級 CHECK：ck_clinic_field_settings_hidden_not_required（隱藏欄位不得同時設為必填或必填角色）[01_03/D-01]
│  └─ 🟢 新增｜資料遷移：為既有診所紀錄冪等補齊 10 列預設欄位規則（全顯示、選填）[01_03/D-01][01_03/D-15]
└─ 🟢 新增｜資料表 user_permission_overrides（Hybrid RBAC 個人權限差異覆寫表）[01_03/D-07]
   ├─ 🟢 新增｜欄位：id(UUID PK)、clinic_id(FK RESTRICT)、user_id(FK RESTRICT)、permission(64)、effect(CHECK GRANT/DENY)、created_at、updated_at [01_03/D-07]
   └─ 🟢 新增｜索引與唯一：uq_user_permission_overrides_user_perm(user_id, permission)、ix_user_permission_overrides_clinic_user(clinic_id, user_id) [01_03/D-07]
```

> 註：`01_03` 其餘無獨立 API 入口之純共用底座與架構選型決策（`01_03/D-01`、`D-02`、`D-03`、`D-07`、`D-14`、`D-15`）全數集中收錄於 `01_03/決策紀錄.md`（共 15/15 條皆為 `✅ 已審核`）。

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
- **`01_02`**：Loop `3/8` 通過（Loop 1 修正 Pyright strict 集合與索引型別、`InputProps` React 19 `ref` 型別與 Ruff/Prettier 格式；Loop 2 全量靜態檢查、21 條 `import-linter`、真實 Docker 提測容器＋真實 PostgreSQL 16 / Redis 7 整合測試＋真實瀏覽器 6/6 E2E 全通關；Loop 3 針對瀏覽器實測發現的登出瞬間快取重抓優化為 `removeQueries` 並完成最終 `make check` 全綠燈）
  - **實跑指令與結果**：
    - `make sync-contracts && make check`（`check-contracts` OpenAPI 契約零漂移、`ruff check`、`ruff format --check`、`pyright` 0 errors、`lint-imports` **21 kept / 0 broken**、`pytest` **20 passed**、`eslint` 0 errors、`prettier --check`、`tsc --noEmit`、`vitest run` **7 files / 9 passed**、`vite build`）→ 全數通過
    - `docker compose config --quiet`、`docker compose -f deploy/docker-compose.test.yml config --quiet` → 通過
    - `APP_ENV=production bash deploy/scripts/reset-test-env.sh` → 成功以非零退出碼硬阻擋
    - **真實 Docker 提測環境與真實 PostgreSQL 16 / Redis 7 驗證**：
      - `docker compose -f deploy/docker-compose.test.yml up --build -d --wait` → 自動完成 `alembic upgrade head`（`0001` → `0002_auth_staff_clinic_audit`）與 `bootstrap_platform`（`created_clinic=True, created_platform_admin=True`），4 容器全數 Healthy
      - `MEDHUB_TEST_DATABASE_URL=...:5433/medhub_test MEDHUB_TEST_REDIS_URL=redis://localhost:6380/0 uv run pytest tests/integration/test_auth_platform_audit_e2e.py -v` → **6/6 PASSED**（真實 PostgreSQL 16 CHECK／雙 Partial Unique Index／SQL 分級過濾＋真實 Redis 7 Pipeline 全數實測通過）
      - 重跑 `bootstrap_platform` → 冪等確認（`created_clinic=False, created_platform_admin=False`）
      - `APP_ENV=test RESET_VIA_DOCKER=true bash deploy/scripts/reset-test-env.sh` → 清空並重建基線＋冪等初始化成功
    - **真實瀏覽器 E2E 實測（`http://localhost:5174`）**：6/6 步驟全過（`/system-status` 正常 → `/platform/login` 平台登入 → `/platform` 建立診所負責人並彈出一次性臨時密碼 → `/login` 雙軌登入 → E12 手動打 `/dashboard` 強制鎖回 `/force-change-password` → 改密進 `/dashboard` → `/settings/profile` 切 `en` 重整後持久化 → `/audit-logs` 完整查見 4 筆唯讀稽核含平台建立與 Trace ID，無未處理 JS 錯誤）
    - `docker compose -f deploy/docker-compose.test.yml down -v` → 測試容器、網路與資料卷已徹底清理回收
  - **新增／擴充測試檔案清單**（全數標註「測試原因／保護點＋開發文件出處」）：
    - 後端（新增 3 檔、擴充 1 檔／新增 11 測試，全專案累計 20 測試）：
      - `apps/api/tests/unit/test_security_hashers.py`（2 測試：Argon2id 隨機鹽與 12 碼無混淆臨時密碼、員工卡 HMAC-SHA256 與末 4 碼遮罩）
      - `apps/api/tests/unit/test_permissions_and_csrf.py`（2 測試：語意化權限聯集與平台隔離、`CsrfHeaderMiddleware` 403 防護）
      - `apps/api/tests/unit/test_guardrails.py`（新增 1 測試：正式環境 `COOKIE_SECURE` 與 `CREDENTIAL_HASH_SECRET` 啟動硬阻擋）
      - `apps/api/tests/integration/test_auth_platform_audit_e2e.py`（6 整合測試，含雙模式 `auth_test_harness.py`：平台開通與 E10、首登強制改密 E12 與 Session Fixation 輪換、員工卡刷卡與 E9/E11 防呆、多裝置登出／全撤銷與停用 0 秒失效、E6 緊急救援與 24h 過期、安全稽核角色分級隔離與篩選）
    - 前端（新增 3 檔、擴充 2 檔／新增 4 測試，全專案累計 9 測試）：
      - `apps/web/src/locales/locales.test.ts`（鎖定 `audit`/`auth`/`common`/`platform` 四 namespace 三語鍵值 100% 一致）
      - `apps/web/src/lib/api/http-client.test.ts`（新增 1 測試：POST/PATCH 自動帶 `X-Requested-With: MedHub`、GET 不強制附加）
      - `apps/web/src/features/auth/pages/LoginPage.test.tsx`（1 測試：雙軌頁籤動態渲染＋僅卡模式隱藏帳密與折疊 E6 救援入口）
      - `apps/web/src/features/auth/components/AuthGuard.test.tsx`（1 測試：未登入導 `/login`、`mustChangePassword=true` 強制鎖導 `/force-change-password`）
      - `apps/web/src/features/auth/pages/ProfileSettingsPage.test.tsx`（1 測試：末 4 碼綁卡提示、改密一致驗證與 `PATCH /api/v1/me/locale` 呼叫）
- **`01_03`**：Loop `2/8` 通過（Loop 1 修正 14 處 Pyright strict 泛型／list factory 型別、3 處 Ruff 項目、2 支前端 hook 修正引用 `AUTH_CURRENT_USER_QUERY_KEY`／`AUTH_LOGIN_OPTIONS_QUERY_KEY`、3 處前端測試非空斷言與格式化；Loop 2 全量靜態檢查、24 條 `import-linter`、前後端自動化測試、真實 Docker 提測環境＋真實 PostgreSQL 16 / Redis 7 整合 E2E＋真實 Chromium 11/11 全流程互動實測全數綠燈）
  - **實跑指令與結果**：
    - `make sync-contracts && make check`（`check-contracts` OpenAPI 契約零漂移、`ruff check` 0 errors、`ruff format --check` 218 files formatted、`pyright` 0 errors、`lint-imports` **24 kept / 0 broken**、`pytest` **30 passed**、`eslint` 0 errors、`prettier --check`、`tsc --noEmit` 0 errors、`vitest run` **9 files / 13 passed**、`vite build`）→ 全數通過
    - `docker compose config --quiet`、`docker compose -f deploy/docker-compose.test.yml config --quiet` → 通過
    - **真實 Docker 提測環境與真實 PostgreSQL 16 / Redis 7 驗證**：
      - `docker compose -f deploy/docker-compose.test.yml up -d --build --wait` → 自動執行 `alembic upgrade head`（`0001` → `0002` → `0003_clinic_settings_staff_rbac`）、`bootstrap_platform` 與 `seed_dev`（`created_users=6, existing_users=0, created_badges=6`），4 容器全數 Healthy
      - 重跑 `python -m medhub_api.scripts.seed_dev` → 冪等確認（`created_users=0, existing_users=6, created_badges=0`）
      - `APP_ENV=production python -m medhub_api.scripts.seed_dev` → 成功以非零退出碼硬阻擋
      - `MEDHUB_TEST_DATABASE_URL=...:5433/medhub_test MEDHUB_TEST_REDIS_URL=redis://127.0.0.1:6380/0 uv run pytest -v tests/integration/test_auth_platform_audit_e2e.py tests/integration/test_clinic_and_staff_e2e.py` → **10/10 PASSED**（真實 PostgreSQL 16 表級 CHECK、真實 `SELECT ... FOR UPDATE` 併發序列化與真實 Redis 7 Pipeline 即時撤銷全數通過）
      - API 容器日誌檢查：0 未處理例外／Traceback／HTTP 500
    - **真實 Chromium 瀏覽器全流程 E2E 實測（`http://localhost:5174`）**：11/11 步驟全過（0 Console 錯誤、0 Page Error、0 HTTP 5xx）：
      1. 診所負責人帳密登入進 `/dashboard` 並顯示全部功能入口
      2. `/settings/profile` 正確顯示個人 5 項預置擴充欄位與末 4 碼綁卡提示
      3. `/clinic/settings` Tab 1：9 碼醫事機構代碼阻擋提示 → 10 碼小寫自動轉大寫 `AB35010001` 儲存成功
      4. `/clinic/settings` Tab 2：核心 7 欄鎖定清單、管制藥品永遠選填標示、隱藏診療科別自動清除並停用必填、醫師執業執照設必填儲存成功
      5. `/clinic/settings` Tab 3：E3 全關阻擋提示 → 切僅員工卡模式成功 → 還原雙軌模式
      6. `/staff` 新增醫師動態觸發執業執照必填＋現場綁卡＋彈出一次性臨時密碼對話框
      7. `/staff` 編輯一般員工開啟 ⚖️ 法定醫事職責權限觸發風險確認彈窗 → 確認轉 GRANT 儲存成功
      8. `/staff` 員工卡彈窗顯示末 4 碼並完成掛失解除綁定
      9. 負責人 `/audit-logs` 完整查見全部 `01_03` 新稽核事件
      10. 登出改以管理員刷卡登入（`DEMO-BADGE-0002`）驗證雙軌進場正常
      11. 管理員 `/clinic/settings` 唯讀且無欄位規則／政策分頁、`/staff` 見負責人列為「負責人保護（唯讀）」且無管理按鈕、`/audit-logs` 表格嚴格遮罩高權限政策與欄位規則異動紀錄
    - `docker compose -f deploy/docker-compose.test.yml down -v` → 測試容器、網路與資料卷已徹底清理回收
  - **新增／擴充測試檔案清單**（全數標註「測試原因／保護點＋開發文件出處」）：
    - 後端（新增 3 檔、擴充 3 檔／新增 10 測試，全專案累計 **30 測試**）：
      - `apps/api/tests/unit/test_permissions_and_csrf.py`（擴充為 3 測試：Hybrid RBAC 聯集＋GRANT/DENY 優先序與平台隔離、24 項 `PermissionCatalog` 完整度與 🔒／⚖️ 標記、`CsrfHeaderMiddleware` 防護）
      - `apps/api/tests/unit/test_clinic_field_rules.py`（新增 3 測試：醫事機構代碼 `^[A-Z0-9]{10}$` 與中文執照字號放行、隱藏自動清必填與管藥永選填防呆、`medical_license_number` 依角色交集動態必填評估）
      - `apps/api/tests/unit/test_seed_dev_guardrails.py`（新增 2 測試：`APP_ENV=production` 硬阻擋、`seed_dev` 6 角色＋6 卡＋10 規則冪等實測）
      - `apps/api/tests/unit/test_guardrails.py`（更新配合真庫版 `seed_dev` 保留 production 硬阻擋驗證）
      - `apps/api/tests/integration/auth_test_harness.py`（擴充支援 `01_03` 全部 Repository、記憶體版 UoW rollback 與 `asyncio.Lock` 模擬 `FOR UPDATE`，並維持雙模式直連真實 PG16+Redis7）
      - `apps/api/tests/integration/test_clinic_and_staff_e2e.py`（新增 4 支大型整合 E2E 測試：診所資料與欄位規則全流程、高權限政策 E3/E4 與 `FOR UPDATE` 併發序列化、員工全生命週期防線 E1/E2/防自鎖/E5/E7/E8/E10/0 秒停用與卡回收、Hybrid RBAC 0 秒生效覆寫與個人擴充欄位）
    - 前端（新增 2 檔、擴充 1 檔／新增 4 測試，全專案累計 **13 測試**）：
      - `apps/web/src/locales/locales.test.ts`（擴充鎖定 `audit`/`auth`/`clinic`/`common`/`platform`/`staff` 六大 namespace 三語鍵值 100% 一致）
      - `apps/web/src/features/clinic/pages/ClinicSettingsPage.test.tsx`（新增 2 測試：Admin 唯讀且隱藏欄位規則／政策分頁、負責人 3 分頁互動＋隱藏自動清必填＋E4 錯誤訊息）
      - `apps/web/src/features/staff/pages/StaffManagementPage.test.tsx`（新增 2 測試：Admin 見負責人保護徽章且隱藏管理按鈕、負責人動態角色必填＋Hybrid RBAC ⚖️ 風險確認彈窗＋員工卡綁定流程）
