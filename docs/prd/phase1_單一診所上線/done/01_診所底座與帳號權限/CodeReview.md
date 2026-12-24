# 01：診所底座與帳號權限 — Code Review

- **所屬 PRD**：[01_診所底座與帳號權限](./01_診所底座與帳號權限.md)
- **核實狀態**：`✅ 實作核實版（01_01、01_02 皆已對照固定版本程式碼與真實 Docker／瀏覽器實測核實；01_03 待後續審查補入）`
- **已收錄開發任務包**：`01_01`（✅ 實作核實完成）、`01_02`（✅ 實作核實完成，停於獨立 worktree `../medhub-wt-01_02` 待掃碼驗收；`01_03` 待後續審查補入）
- **最新更新日期**：2026-12-23
- **同步至 `docs/api-state/專案API現況.md` 狀態**：⏳ 尚未同步（待實作核實、審查 OK 且提測通過後由 `sync-docs` 手動同步）

---

## 0. 設計基準樹差異與文件／決策體檢（最高優先顯示）

- **`01_01`（✅ 已實作核實）**：
  - **相對設計基準樹有無改動**：`無改動（100% 依原定設計基準樹實作）`
  - **開發文件.md / 決策紀錄.md 是否於實作期異動**：否
  - **未審核決策**：無（`01_01/D-01` ～ `01_01/D-24` 共 24 條皆為 `✅ 已審核`）
- **`01_02`（✅ 已實作核實，待使用者掃碼驗收後合併 main）**：
  - **相對設計基準樹有無改動**：`微幅結構入口對齊（1 處，業務行為零變更）`
    - **API `10｜POST /api/v1/platform/auth/login`**：建立平台 Session 步驟原設計基準樹標示 `[共用: SessionCommandService]` → 實作對齊 `開發文件.md` 跨 Boundary 寫入鐵律（§架構與模組設計 #2）與 `import-linter` 硬契約（禁止 `platform` 直接匯入 `auth.services.commands`），改經薄封裝 `[共用: CreateSessionUseCase]` 轉呼 `SessionCommandService`，業務邏輯、Redis Key 與回傳契約 100% 一致。其餘 12 支 API 與 Migration `0002` Schema 變更樹皆 100% 依設計基準樹原樣實作。
  - **開發文件.md / 決策紀錄.md 是否於實作期異動**：否（零異動）
  - **未審核決策**：無（`01_02/D-01` ～ `01_02/D-31` 共 **31/31 條皆為 `✅ 已審核`**）

---

## 1. 總覽與業務分類清單

建立 MedHub 大 Phase 1 專案骨架、前後端共用底座、OpenAPI 契約同步、全 Docker 雙環境（`01_01` 已完成），以及診所雙軌認證、語意化權限、平台開通救援與安全稽核（`01_02` 已實作核實；後續 `01_03` 新增之業務 API 將隨審查陸續補齊於本清單）。

### 系統底座 → 系統健康檢查與聯調
- `01｜GET /api/v1/health`｜系統健康檢查｜需求依據：`01_01 開發文件 §API #1`｜燈號：`🟢 新增`（✅ `01_01` 實作核實）

### 身分認證 → 診所雙軌登入（✅ `01_02` 實作核實）
- `02｜GET /api/v1/auth/login-options`｜取得診所登入選項與預設語系｜需求依據：`01_02 開發文件 §API #1`｜燈號：`🟢 新增`
- `03｜POST /api/v1/auth/login/password`｜診所帳號密碼登入（含 E6 救援通道）｜需求依據：`01_02 開發文件 §API #2`｜燈號：`🟢 新增`
- `04｜POST /api/v1/auth/login/badge`｜診所員工卡純刷卡登入｜需求依據：`01_02 開發文件 §API #3`｜燈號：`🟢 新增`

### 身分認證 → 認證守門、個人資訊與多裝置登出（✅ `01_02` 實作核實）
- `05｜GET /api/v1/auth/me`｜取得目前登入者資訊與權限上下文（含共用認證守門）｜需求依據：`01_02 開發文件 §API #6`｜燈號：`🟢 新增`
- `06｜POST /api/v1/auth/logout`｜單裝置登出｜需求依據：`01_02 開發文件 §API #4`｜燈號：`🟢 新增`
- `07｜POST /api/v1/auth/logout-all`｜一鍵登出全部裝置｜需求依據：`01_02 開發文件 §API #5`｜燈號：`🟢 新增`

### 個人設定 → 密碼變更與介面語系偏好（✅ `01_02` 實作核實）
- `08｜POST /api/v1/me/change-password`｜自行／首登強制改密（含 Session 輪換）｜需求依據：`01_02 開發文件 §API #7`｜燈號：`🟢 新增`
- `09｜PATCH /api/v1/me/locale`｜更新個人介面語系偏好｜需求依據：`01_02 開發文件 §API #8`｜燈號：`🟢 新增`

### 平台管理員專區 → 獨立登入、開通與 E6 緊急救援（✅ `01_02` 實作核實）
- `10｜POST /api/v1/platform/auth/login`｜平台管理員獨立登入｜需求依據：`01_02 開發文件 §API #9`｜燈號：`🟢 新增`
- `11｜GET /api/v1/platform/clinic-owners`｜查詢診所負責人清單與登入模式摘要｜需求依據：`01_02 開發文件 §API #10`｜燈號：`🟢 新增`
- `12｜POST /api/v1/platform/clinic-owners`｜建立診所負責人與一次性臨時密碼｜需求依據：`01_02 開發文件 §API #11`｜燈號：`🟢 新增`
- `13｜POST /api/v1/platform/clinic-owners/{userId}/rescue`｜E6 緊急救援診所負責人｜需求依據：`01_02 開發文件 §API #12`｜燈號：`🟢 新增`

### 安全稽核 → 唯讀分級查詢（✅ `01_02` 實作核實）
- `14｜GET /api/v1/audit-logs`｜唯讀查詢安全稽核紀錄（依角色分級過濾）｜需求依據：`01_02 開發文件 §API #13`｜燈號：`🟢 新增`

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

### 01｜GET /api/v1/health — 系統健康檢查（🟢 新增｜✅ `01_01` 實作核實）
- **操作位置**：首頁 `/`（`01_02` 起移至 `/system-status`）系統就緒頁（`apps/web/src/features/system/pages/SystemStatusPage.tsx`）或 Docker Healthcheck／外部探測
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

> 註：`01_01` 僅此 1 支真實 API；其餘無獨立 API 入口的純共用底座與架構選型決策（`01_01/D-07`～`D-24`）皆集中收錄於 `01_01/決策紀錄.md`（全數 `✅ 已審核`）。

---

### 02｜GET /api/v1/auth/login-options — 取得診所登入選項與預設語系（🟢 新增｜✅ `01_02` 實作核實）
- **操作位置**：診所登入頁 `/login`（`apps/web/src/features/auth/pages/LoginPage.tsx`）載入時
- **真實入口**：`GET /api/v1/auth/login-options`（`modules/auth/controllers/auth_controller.py` → `get_login_options_query_use_case.py` → `ClinicQueryService`）
- **輸入／回傳摘要**：無請求參數；回傳 `200` + `LoginOptionsResponseDto`（`clinicId`、`clinicName`、`defaultLocale`、`allowPasswordLogin`、`allowBadgeLogin`）。
- **快取／外部副作用**：唯讀查詢單診所公開設定，無寫入副作用。

```text
操作位置：診所登入頁 /login 載入 [01_02/D-10]
└─ 🟢 新增｜GET /api/v1/auth/login-options（公開免登入）[01_02/D-10]
   ├─ 🟣 複用｜取值：讀取或生成 Trace ID [共用: TraceIdMiddleware] [01_01/D-03]
   ├─ 🟢 新增｜取值：查單診所公開顯示名稱、預設語系與登入政策開關（ClinicQueryService）[01_02/D-10][01_02/D-19]
   └─ 🟢 新增｜回傳 200 LoginOptionsResponseDto（camelCase）[01_02/D-10][01_01/D-06]
```

---

### 03｜POST /api/v1/auth/login/password — 診所帳號密碼登入（🟢 新增｜✅ `01_02` 實作核實）
- **操作位置**：診所登入頁 `/login`（帳密頁籤，或僅卡模式下之折疊 E6 救援入口）
- **真實入口**：`POST /api/v1/auth/login/password`（`modules/auth/controllers/auth_controller.py` → `login_with_password_use_case.py` → `ClinicQueryService` / `StaffQueryService` / `SessionCommandService` / `WriteAuditLogUseCase`）
- **輸入／回傳摘要**：`{ email, password }`；成功回 `200` + `CurrentUserResponseDto` 並設 `HttpOnly` `medhub_session` Cookie；關閉帳密且非救援回 `403 PASSWORD_LOGIN_DISABLED`；帳號不存在／停用／未設密／密錯統一回 `401 INVALID_CREDENTIALS`。
- **快取／外部副作用**：寫入 Redis Session 與 `user_sessions` 集合，並寫入 PostgreSQL `audit_logs`（成功或失敗）。

```text
操作位置：診所登入頁 /login 帳密送出
└─ 🟢 新增｜POST /api/v1/auth/login/password（公開、診所層專用）[PRD 01 §4.3 #1]
   ├─ 🟣 複用｜取值：讀取或生成 Trace ID [共用: TraceIdMiddleware] [01_01/D-03]
   ├─ 🟢 新增｜驗證：CSRF 自訂 Header（X-Requested-With: MedHub）[共用: CsrfHeaderMiddleware] [01_02/D-04]
   ├─ 🟢 新增｜取值：查診所登入政策（ClinicQueryService）與小寫正規化 Email 之診所帳號（StaffQueryService）[01_02/D-19]
   ├─ 🟢 新增｜驗證：是否允許帳密登入 [01_02/D-15][PRD 01 §4.3 #1, E6]
   │  ├─ 🟢 新增｜診所開啟帳密 → 通過 [PRD 01 §4.3 #1]
   │  └─ 🟢 新增｜診所關閉帳密 → 僅放行有效 CLINIC_OWNER 且未逾 24h 救援窗（E6）[01_02/D-15]
   │     └─ 🟢 新增｜否則寫 LOGIN_FAILED 稽核 → 403 PASSWORD_LOGIN_DISABLED [01_02/D-15][01_02/D-11]
   ├─ 🟢 新增｜驗證：帳號存在、啟用(E11)、已設密(E9)且 Argon2id 非阻塞密碼相符 [01_02/D-02][01_02/D-11][PRD 01 §4.3 #4, E9, E11]
   │  └─ 🟢 新增｜任一不符 → 寫 LOGIN_FAILED（記真實 failureReason、絕不記明文密碼）→ 401 INVALID_CREDENTIALS [01_02/D-11]
   ├─ 🟢 新增｜建立全新 Redis Opaque Session 並註冊至 user_sessions 裝置集合 [共用: SessionCommandService] [01_02/D-03]
   ├─ 🟢 新增｜寫入 LOGIN_SUCCEEDED 稽核（authMethod=PASSWORD, usedRescueChannel）[共用: WriteAuditLogUseCase] [01_02/D-03][PRD 01 §4.6]
   └─ 🟢 新增｜回傳 200 CurrentUserResponseDto（camelCase）＋ Set-Cookie（HttpOnly/SameSite=Lax）[01_02/D-03][01_01/D-06]
```

---

### 04｜POST /api/v1/auth/login/badge — 診所員工卡純刷卡登入（🟢 新增｜✅ `01_02` 實作核實）
- **操作位置**：診所登入頁 `/login`（員工卡純刷卡面板，USB 刷卡機掃入 Enter 即送出）
- **真實入口**：`POST /api/v1/auth/login/badge`（`modules/auth/controllers/auth_controller.py` → `login_with_badge_use_case.py` → `ClinicQueryService` / `StaffQueryService.verify_badge_credential` / `SessionCommandService` / `WriteAuditLogUseCase`）
- **輸入／回傳摘要**：`{ badgeCode }`；成功回 `200` + `CurrentUserResponseDto` 並設 `HttpOnly` Cookie；關閉刷卡回 `403 BADGE_LOGIN_DISABLED`；查無有效綁定卡或已停用回 `401 INVALID_BADGE_CREDENTIAL`。
- **快取／外部副作用**：寫入 Redis Session 與 `user_sessions` 集合，並寫入 PostgreSQL `audit_logs`（失敗僅記末 4 碼 `displayHint`，絕不記原卡號）。

```text
操作位置：診所登入頁 /login 感應刷卡送出
└─ 🟢 新增｜POST /api/v1/auth/login/badge（公開、診所層專用）[PRD 01 §4.3 #1]
   ├─ 🟣 複用｜取值：讀取或生成 Trace ID [共用: TraceIdMiddleware] [01_01/D-03]
   ├─ 🟣 複用｜驗證：CSRF 自訂 Header（X-Requested-With: MedHub）[共用: CsrfHeaderMiddleware] [01_02/D-04]
   ├─ 🟢 新增｜取值驗證：查診所是否開啟員工卡登入（ClinicQueryService.allow_badge_login）[PRD 01 §4.2, §4.3 #1]
   │  └─ 🟢 新增｜關閉 → 寫 LOGIN_FAILED 稽核 → 403 BADGE_LOGIN_DISABLED [01_02/D-11][PRD 01 §4.3 #1, §4.6]
   ├─ 🟢 新增｜標準化卡號（trim）計算 HMAC-SHA256 雜湊與末 4 碼 displayHint [01_02/D-05]
   ├─ 🟢 新增｜取值驗證：反查有效綁定持卡人與角色 [共用: StaffQueryService.verify_badge_credential] [01_02/D-05][01_02/D-21][PRD 01 §4.3 #3, E11]
   │  └─ 🟢 新增｜查無卡或已停用(E11) → 寫 LOGIN_FAILED（僅記 displayHint、不記原卡號）→ 401 INVALID_BADGE_CREDENTIAL [01_02/D-11][01_02/D-05]
   ├─ 🟣 複用｜建立全新 Redis Opaque Session 並註冊至 user_sessions 裝置集合 [共用: SessionCommandService] [01_02/D-03]
   ├─ 🟣 複用｜寫入 LOGIN_SUCCEEDED 稽核（authMethod=STAFF_BADGE, displayHint）[共用: WriteAuditLogUseCase] [01_02/D-03][PRD 01 §4.6]
   └─ 🟢 新增｜回傳 200 CurrentUserResponseDto（camelCase）＋ Set-Cookie（HttpOnly/SameSite=Lax）[01_02/D-03][01_01/D-06]
```

---

### 05｜GET /api/v1/auth/me — 取得目前登入者資訊與權限上下文（🟢 新增｜✅ `01_02` 實作核實）
- **操作位置**：前端 App 初始化、路由守門切換（`AuthGuard`）與個人設定頁 `/settings/profile` 載入
- **真實入口**：`GET /api/v1/auth/me`（`modules/auth/controllers/auth_controller.py` → `auth/guards.py` → `get_current_user_profile_query_use_case.py` → `ClinicQueryService` / `StaffQueryService`）
- **輸入／回傳摘要**：Cookie `medhub_session`；成功回 `200` + `CurrentUserResponseDto`（身分、角色、語意化權限清單、`mustChangePassword`、`effectiveLocale`、綁卡末 4 碼提示）；未登入／失效回 `401`。
- **快取／外部副作用**：唯讀查 Redis Session 與 PostgreSQL 最新帳號／診所快照；若帳號已停用則立即刪除該筆 Redis Session。

```text
操作位置：前端 App 初始化 / 路由守門 / 個人設定頁 /settings/profile
└─ 🟢 新增｜GET /api/v1/auth/me（需已登入，白名單允許 mustChangePassword=true）[01_02/D-14][PRD 01 §4.4 #4, E12]
   ├─ 🟣 複用｜取值：讀取或生成 Trace ID [共用: TraceIdMiddleware] [01_01/D-03]
   ├─ 🟢 新增｜取值驗證：認證守門（讀 medhub_session Cookie → 查 Redis Session）[共用: auth/guards.py] [01_02/D-03][01_02/D-12][01_02/D-25]
   │  ├─ 🟢 新增｜無 Cookie → 401 UNAUTHORIZED [01_02/D-03]
   │  └─ 🟢 新增｜Redis 查無 Session → 401 SESSION_REVOKED [01_02/D-03]
   ├─ 🟢 新增｜取值驗證：即時查帳號最新快照（is_active、roles、must_change_password）[共用: VerifySessionQueryUseCase] [01_02/D-12]
   │  └─ 🟢 新增｜帳號不存在或已停用 → 立即刪 Redis Session → 401 SESSION_REVOKED [01_02/D-12][PRD 01 §4.4 #2, E11]
   ├─ 🟢 新增｜依角色聯集解析語意化權限集合並注入 AuthContext（PermissionResolver）[01_02/D-06][01_02/D-25][PRD 01 §2]
   ├─ 🟢 新增｜取值：查診所預設語系（ClinicQueryService）與綁卡末 4 碼提示（StaffQueryService），計算 effectiveLocale [01_02/D-22][01_02/D-05][PRD 01 §4.4 #4, §4.5]
   └─ 🟢 新增｜回傳 200 CurrentUserResponseDto（camelCase）[01_02/D-22][01_01/D-06]
```

---

### 06｜POST /api/v1/auth/logout — 單裝置登出（🟢 新增｜✅ `01_02` 實作核實）
- **操作位置**：頂部導覽列「登出」按鈕（含 `/force-change-password` 強制改密頁）
- **真實入口**：`POST /api/v1/auth/logout`（`modules/auth/controllers/auth_controller.py` → `logout_use_case.py` → `SessionCommandService` / `WriteAuditLogUseCase`）
- **輸入／回傳摘要**：無請求 Body；回傳 `200` + `{ ok: true }` 並清除 `medhub_session` Cookie。
- **快取／外部副作用**：僅刪除目前裝置之 Redis Session 並從 `user_sessions` 集合移除（不影響同帳號其他裝置），並寫入 `LOGOUT` 稽核。

```text
操作位置：頂部導覽列「登出」按鈕（含強制改密頁）
└─ 🟢 新增｜POST /api/v1/auth/logout（需已登入，白名單允許 mustChangePassword=true）[01_02/D-14][PRD 01 §4.4]
   ├─ 🟣 複用｜取值：讀取或生成 Trace ID [共用: TraceIdMiddleware] [01_01/D-03]
   ├─ 🟣 複用｜驗證：CSRF 自訂 Header（X-Requested-With: MedHub）[共用: CsrfHeaderMiddleware] [01_02/D-04]
   ├─ 🟣 複用｜取值驗證：認證守門（驗證 Redis Session 與帳號最新狀態）[共用: auth/guards.py] [01_02/D-03][01_02/D-12]
   ├─ 🟣 複用｜刪除目前裝置 Redis Session 並從 user_sessions 集合移除 [共用: SessionCommandService] [01_02/D-23][01_02/D-03]
   ├─ 🟣 複用｜寫入 LOGOUT 安全稽核紀錄 [共用: WriteAuditLogUseCase] [01_02/D-23][PRD 01 §4.6 #4]
   └─ 🟢 新增｜回傳 200 { ok: true } 並清除 medhub_session Cookie [01_02/D-23][01_01/D-06]
```

---

### 07｜POST /api/v1/auth/logout-all — 一鍵登出全部裝置（🟢 新增｜✅ `01_02` 實作核實）
- **操作位置**：個人設定頁 `/settings/profile`「一鍵登出全部裝置」按鈕（亦允許強制改密頁呼叫）
- **真實入口**：`POST /api/v1/auth/logout-all`（`modules/auth/controllers/auth_controller.py` → `logout_all_devices_use_case.py` → `RevokeAllUserSessionsUseCase` / `WriteAuditLogUseCase`）
- **輸入／回傳摘要**：無請求 Body；回傳 `200` + `{ ok: true, revokedCount }` 並清除 `medhub_session` Cookie。
- **快取／外部副作用**：透過 Redis `SMEMBERS` ＋ Pipeline 批次刪除該帳號所有裝置 Session（0 秒全裝置即時失效），並寫入 `LOGOUT_ALL_DEVICES` 稽核。

```text
操作位置：個人設定頁 /settings/profile「一鍵登出全部裝置」按鈕
└─ 🟢 新增｜POST /api/v1/auth/logout-all（需已登入，白名單允許 mustChangePassword=true）[01_02/D-14][PRD 01 §4.4 #4]
   ├─ 🟣 複用｜取值：讀取或生成 Trace ID [共用: TraceIdMiddleware] [01_01/D-03]
   ├─ 🟣 複用｜驗證：CSRF 自訂 Header（X-Requested-With: MedHub）[共用: CsrfHeaderMiddleware] [01_02/D-04]
   ├─ 🟣 複用｜取值驗證：認證守門（驗證 Redis Session 與帳號最新狀態）[共用: auth/guards.py] [01_02/D-03][01_02/D-12]
   ├─ 🟢 新增｜批次撤銷該帳號所有裝置 Redis Session（SMEMBERS + Pipeline DEL）[共用: RevokeAllUserSessionsUseCase] [01_02/D-24][01_02/D-03]
   ├─ 🟣 複用｜寫入 LOGOUT_ALL_DEVICES 安全稽核紀錄（含 revokedCount）[共用: WriteAuditLogUseCase] [01_02/D-24][PRD 01 §4.6 #4]
   └─ 🟢 新增｜回傳 200 { ok: true, revokedCount } 並清除 medhub_session Cookie [01_02/D-24][01_01/D-06]
```

---

### 08｜POST /api/v1/me/change-password — 自行／首登強制改密（🟢 新增｜✅ `01_02` 實作核實）
- **操作位置**：首次／重設後強制改密頁 `/force-change-password`，或個人設定頁 `/settings/profile`「修改密碼」表單
- **真實入口**：`POST /api/v1/me/change-password`（`modules/auth/controllers/profile_controller.py` → `change_own_password_use_case.py` → `UpdateUserPasswordUseCase` / `WriteAuditLogUseCase` / `RevokeAllUserSessionsUseCase` / `SessionCommandService`）
- **輸入／回傳摘要**：`{ currentPassword, newPassword }`；成功回 `200` + `CurrentUserResponseDto` 並以 `Set-Cookie` 寫入輪換後全新 Session；規則不符回 `400`（`PASSWORD_TOO_SHORT` / `PASSWORD_NOT_SET` / `CURRENT_PASSWORD_INCORRECT` / `PASSWORD_SAME_AS_TEMPORARY`）。
- **快取／外部副作用**：單一 PostgreSQL Transaction 更新密碼雜湊、清除 `must_change_password` 並寫入 `PASSWORD_CHANGED` 稽核；提交後撤銷所有舊裝置 Redis Session 並立即為目前裝置頒發全新 Session。

```text
操作位置：/force-change-password 或 /settings/profile「修改密碼」送出
└─ 🟢 新增｜POST /api/v1/me/change-password（需已登入，白名單允許 mustChangePassword=true）[01_02/D-14][PRD 01 §4.3 #4, §4.4 #4]
   ├─ 🟣 複用｜取值：讀取或生成 Trace ID [共用: TraceIdMiddleware] [01_01/D-03]
   ├─ 🟣 複用｜驗證：CSRF 自訂 Header（X-Requested-With: MedHub）[共用: CsrfHeaderMiddleware] [01_02/D-04]
   ├─ 🟣 複用｜取值驗證：認證守門（驗證 Redis Session 與帳號最新狀態）[共用: auth/guards.py] [01_02/D-03][01_02/D-12]
   ├─ 🟢 新增｜驗證：新密碼長度 >= 8 碼（不強迫大小寫符號）[01_02/D-26][PRD 01 §4.3 #4]
   │  └─ 🟢 新增｜不足 8 碼 → 400 PASSWORD_TOO_SHORT [01_02/D-26][PRD 01 §4.3 #4]
   ├─ 🟢 新增｜取值驗證：查帳號最新密碼雜湊，驗證已設密碼(E9)且舊密碼 Argon2id 相符 [01_02/D-26][01_02/D-02][PRD 01 E9]
   │  ├─ 🟢 新增｜未設過密碼(password_hash IS NULL) → 400 PASSWORD_NOT_SET [01_02/D-26][PRD 01 E9]
   │  └─ 🟢 新增｜舊密碼不符 → 400 CURRENT_PASSWORD_INCORRECT [01_02/D-26][PRD 01 §4.4 #4]
   ├─ 🟢 新增｜驗證：若為首次強制改密（must_change_password=True），新密碼不可與臨時密碼相同 [01_02/D-26][PRD 01 §4.3 #4]
   │  └─ 🟢 新增｜相同 → 400 PASSWORD_SAME_AS_TEMPORARY [01_02/D-26][PRD 01 §4.3 #4]
   ├─ 🟣 複用｜於 thread pool 以 Argon2id 計算新密碼雜湊 [共用: PasswordHasher] [01_02/D-02]
   ├─ 🟢 新增｜開啟單一 UnitOfWork 交易（防改密成功但稽核漏記）[01_02/D-27][01_01/D-12]
   │  ├─ 🟢 新增｜更新 password_hash 與 must_change_password=False（UpdateUserPasswordUseCase）[01_02/D-27][PRD 01 §4.3 #4]
   │  └─ 🟣 複用｜同交易寫入 PASSWORD_CHANGED 稽核（標註 wasForcedFirstLogin）[共用: WriteAuditLogUseCase] [01_02/D-27][PRD 01 §4.6]
   ├─ 🟢 新增｜交易提交後執行 Session 輪換（防 Session Fixation）[01_02/D-13]
   │  ├─ 🟣 複用｜撤銷該帳號所有舊裝置 Redis Session [共用: RevokeAllUserSessionsUseCase] [01_02/D-13][01_02/D-24]
   │  └─ 🟣 複用｜立即為目前裝置建立全新 session_id 並註冊集合 [共用: SessionCommandService] [01_02/D-13][01_02/D-03]
   └─ 🟢 新增｜回傳 200 CurrentUserResponseDto（camelCase）＋ Set-Cookie（全新 HttpOnly Session）[01_02/D-13][01_01/D-06]
```

---

### 09｜PATCH /api/v1/me/locale — 更新個人介面語系偏好（🟢 新增｜✅ `01_02` 實作核實）
- **操作位置**：個人設定頁 `/settings/profile`「介面語系」切換
- **真實入口**：`PATCH /api/v1/me/locale`（`modules/auth/controllers/profile_controller.py` → `update_own_locale_use_case.py` → `UpdateUserLocaleUseCase` / `WriteAuditLogUseCase`）
- **輸入／回傳摘要**：`{ locale: "en" | "zh-TW" | "zh-CN" }`；成功回 `200` + `{ preferredLocale, effectiveLocale }`，前端同步覆寫 `useLocaleStore`。
- **快取／外部副作用**：單一 PostgreSQL Transaction 更新 `users.preferred_locale` 並寫入 `LOCALE_UPDATED` 稽核。

```text
操作位置：個人設定頁 /settings/profile「介面語系」切換送出
└─ 🟢 新增｜PATCH /api/v1/me/locale（需已登入，且受 E12 強制改密保護）[01_02/D-14][PRD 01 §4.4 #4, §4.5]
   ├─ 🟣 複用｜取值：讀取或生成 Trace ID [共用: TraceIdMiddleware] [01_01/D-03]
   ├─ 🟣 複用｜驗證：CSRF 自訂 Header（X-Requested-With: MedHub）[共用: CsrfHeaderMiddleware] [01_02/D-04]
   ├─ 🟣 複用｜取值驗證：標準認證守門（驗 Session、啟停與 mustChangePassword=False）[共用: auth/guards.py] [01_02/D-03][01_02/D-12][01_02/D-14]
   ├─ 🟢 新增｜驗證：輸入 locale 須為受支援之 Locale StrEnum（en / zh-TW / zh-CN）[01_02/D-28][01_01/D-07][PRD 01 §4.5]
   ├─ 🟢 新增｜開啟單一 UnitOfWork 交易 [01_02/D-28][01_01/D-12]
   │  ├─ 🟢 新增｜更新 users.preferred_locale（UpdateUserLocaleUseCase）[01_02/D-28][PRD 01 §4.4 #4]
   │  └─ 🟣 複用｜同交易寫入 LOCALE_UPDATED 稽核 [共用: WriteAuditLogUseCase] [01_02/D-28]
   └─ 🟢 新增｜回傳 200 UpdateLocaleResponseDto（{ preferredLocale, effectiveLocale }，camelCase），前端同步覆寫 useLocaleStore [01_02/D-28][01_01/D-06][01_01/D-19]
```

---

### 10｜POST /api/v1/platform/auth/login — 平台管理員獨立登入（🟢 新增｜✅ `01_02` 實作核實）
- **操作位置**：平台管理員獨立登入頁 `/platform/login`（`apps/web/src/features/platform/pages/PlatformLoginPage.tsx`）
- **真實入口**：`POST /api/v1/platform/auth/login`（`modules/platform/controllers/platform_controller.py` → `platform_login_use_case.py` → `StaffQueryService` / `CreateSessionUseCase` / `WriteAuditLogUseCase`）
- **輸入／回傳摘要**：`{ email, password }`；成功回 `200` + `CurrentUserResponseDto`（`accountScope: "PLATFORM"`）並設 `HttpOnly` Cookie；帳密不符或診所帳號誤打一律回 `401 INVALID_CREDENTIALS`。
- **快取／外部副作用**：建立 `accountScope=PLATFORM` 之 Redis Session 與集合索引，並寫入 PostgreSQL `audit_logs`。

```text
操作位置：平台管理員獨立登入頁 /platform/login 送出 [01_02/D-09]
└─ 🟢 新增｜POST /api/v1/platform/auth/login（公開、平台層專屬，不受診所開關影響）[01_02/D-09][PRD 01 §2, E6]
   ├─ 🟣 複用｜取值：讀取或生成 Trace ID [共用: TraceIdMiddleware] [01_01/D-03]
   ├─ 🟣 複用｜驗證：CSRF 自訂 Header（X-Requested-With: MedHub）[共用: CsrfHeaderMiddleware] [01_02/D-04]
   ├─ 🟢 新增｜取值：以小寫正規化 Email 僅查詢 account_scope=PLATFORM 之帳號（StaffQueryService）[01_02/D-09][01_02/D-19]
   ├─ 🟢 新增｜驗證：帳號存在、啟用且 Argon2id 密碼相符 [共用: PasswordHasher] [01_02/D-09][01_02/D-02][01_02/D-11]
   │  └─ 🟢 新增｜任一不符（含診所帳號誤打）→ 寫 LOGIN_FAILED（絕不記明文密碼）→ 401 INVALID_CREDENTIALS [01_02/D-09][01_02/D-11]
   ├─ 🟣 複用｜建立全新 Redis Session（accountScope=PLATFORM, clinicId=null）並註冊集合 [共用: CreateSessionUseCase → SessionCommandService] [01_02/D-03][01_02/D-01]
   ├─ 🟣 複用｜寫入 LOGIN_SUCCEEDED 稽核（actorScope=PLATFORM, authMethod=PASSWORD）[共用: WriteAuditLogUseCase] [01_02/D-03][PRD 01 §4.6]
   └─ 🟢 新增｜回傳 200 CurrentUserResponseDto（camelCase）＋ Set-Cookie（HttpOnly/SameSite=Lax）[01_02/D-09][01_02/D-03][01_01/D-06]
```

---

### 11｜GET /api/v1/platform/clinic-owners — 查詢診所負責人清單與登入模式摘要（🟢 新增｜✅ `01_02` 實作核實）
- **操作位置**：平台管理員專區 `/platform`（`apps/web/src/features/platform/pages/PlatformConsolePage.tsx`）載入時
- **真實入口**：`GET /api/v1/platform/clinic-owners`（`modules/platform/controllers/platform_controller.py` → `platform_list_clinic_owners_query_use_case.py` → `ClinicQueryService` / `StaffQueryService.list_clinic_owners`）
- **輸入／回傳摘要**：Cookie（平台 Session）；回傳 `200` + `PlatformClinicOwnerListResponseDto`（診所登入模式摘要與僅限 `CLINIC_OWNER` 清單，不含一般員工與任何臨床資料）。
- **快取／外部副作用**：唯讀查詢，無寫入副作用。

```text
操作位置：平台管理員專區 /platform 載入 [01_02/D-29]
└─ 🟢 新增｜GET /api/v1/platform/clinic-owners（限 PLATFORM Scope ＋ PLATFORM_OWNER_MANAGE）[01_02/D-29][PRD 01 §2]
   ├─ 🟣 複用｜取值：讀取或生成 Trace ID [共用: TraceIdMiddleware] [01_01/D-03]
   ├─ 🟣 複用｜取值驗證：認證與權限守門（驗 Session、PLATFORM Scope 與 PLATFORM_OWNER_MANAGE）[共用: auth/guards.py] [01_02/D-03][01_02/D-06][01_02/D-12]
   ├─ 🟢 新增｜取值：查單診所登入模式摘要（ClinicQueryService）與僅限 CLINIC_OWNER 之帳號清單（StaffQueryService.list_clinic_owners）[01_02/D-29][PRD 01 §2]
   └─ 🟢 新增｜回傳 200 PlatformClinicOwnerListResponseDto（含綁卡末 4 碼提示與救援截止時間，camelCase）[01_02/D-29][01_02/D-05][01_01/D-06]
```

---

### 12｜POST /api/v1/platform/clinic-owners — 建立診所負責人與一次性臨時密碼（🟢 新增｜✅ `01_02` 實作核實）
- **操作位置**：平台管理員專區 `/platform`「建立診所負責人」表單送出
- **真實入口**：`POST /api/v1/platform/clinic-owners`（`modules/platform/controllers/platform_controller.py` → `platform_create_clinic_owner_use_case.py` → `CreateClinicOwnerUseCase` / `WriteAuditLogUseCase`）
- **輸入／回傳摘要**：`{ email, displayName }`；成功回 `201` + `CreateClinicOwnerResponseDto`（含僅顯示一次之 12 碼 `temporaryPassword`）；重複 Email（含已停用 E10）回 `409 EMAIL_ALREADY_EXISTS`。
- **快取／外部副作用**：單一 PostgreSQL Transaction 建立診所負責人帳號與 `CLINIC_OWNER` 角色，並同交易寫入帶目標診所 `clinic_id` 之 `PLATFORM_OWNER_CREATED` 稽核。

```text
操作位置：平台管理員專區 /platform「建立診所負責人」送出
└─ 🟢 新增｜POST /api/v1/platform/clinic-owners（限 PLATFORM Scope ＋ PLATFORM_OWNER_MANAGE）[PRD 01 §2, §3.1]
   ├─ 🟣 複用｜取值：讀取或生成 Trace ID [共用: TraceIdMiddleware] [01_01/D-03]
   ├─ 🟣 複用｜驗證：CSRF 自訂 Header（X-Requested-With: MedHub）[共用: CsrfHeaderMiddleware] [01_02/D-04]
   ├─ 🟣 複用｜取值驗證：認證與權限守門（驗 PLATFORM Scope ＋ PLATFORM_OWNER_MANAGE）[共用: auth/guards.py] [01_02/D-03][01_02/D-06][01_02/D-12]
   ├─ 🟢 新增｜取值：查預設單診所主檔（ClinicQueryService）並生成 12 碼無混淆一次性臨時密碼 [01_02/D-17][PRD 01 §4.3 #4]
   ├─ 🟣 複用｜於 thread pool 以 Argon2id 計算臨時密碼雜湊 [共用: PasswordHasher] [01_02/D-02]
   ├─ 🟢 新增｜開啟單一 UnitOfWork 交易（防開通成功但稽核漏記）[01_02/D-30][01_01/D-12]
   │  ├─ 🟢 新增｜驗證小寫正規化 Email 本診所未重複（含已停用 E10），建立帳號（must_change_password=True）並指派 CLINIC_OWNER（CreateClinicOwnerUseCase）[01_02/D-30][01_02/D-19][PRD 01 E10]
   │  │  └─ 🟢 新增｜Email 重複 → 409 EMAIL_ALREADY_EXISTS [01_02/D-30][PRD 01 E10]
   │  └─ 🟣 複用｜同交易寫入 PLATFORM_OWNER_CREATED 稽核（帶該 clinic_id、actorScope=PLATFORM、target_is_clinic_owner=True，絕不記臨時密碼明文）[共用: WriteAuditLogUseCase] [01_02/D-17][01_02/D-30][PRD 01 §2, §4.6 #1]
   └─ 🟢 新增｜回傳 201 CreateClinicOwnerResponseDto（含僅顯示一次之 temporaryPassword，camelCase）[01_02/D-17][01_01/D-06]
```

---

### 13｜POST /api/v1/platform/clinic-owners/{userId}/rescue — E6 緊急救援診所負責人（🟢 新增｜✅ `01_02` 實作核實）
- **操作位置**：平台管理員專區 `/platform` 選定負責人點擊「緊急救援」並填寫原因送出
- **真實入口**：`POST /api/v1/platform/clinic-owners/{userId}/rescue`（`modules/platform/controllers/platform_controller.py` → `platform_rescue_clinic_owner_use_case.py` → `ResetOwnerPasswordForRescueUseCase` / `WriteAuditLogUseCase` / `RevokeAllUserSessionsUseCase`）
- **輸入／回傳摘要**：`{ reason }`；成功回 `200` + `RescueClinicOwnerResponseDto`（負責人資料、僅顯示一次之 12 碼 `temporaryPassword` 與 `rescueExpiresAt`）；目標非有效負責人回 `400 TARGET_NOT_ACTIVE_OWNER`。
- **快取／外部副作用**：單一 PostgreSQL Transaction 重設臨時密碼、寫入 24 小時救援截止時間與高敏感 `PLATFORM_OWNER_RESCUED` 稽核；提交後撤銷該負責人所有舊裝置 Redis Session。

```text
操作位置：平台管理員專區 /platform 點擊負責人「緊急救援」填原因送出
└─ 🟢 新增｜POST /api/v1/platform/clinic-owners/{userId}/rescue（限 PLATFORM Scope ＋ PLATFORM_OWNER_RESCUE）[01_02/D-20][PRD 01 §2, E6]
   ├─ 🟣 複用｜取值：讀取或生成 Trace ID [共用: TraceIdMiddleware] [01_01/D-03]
   ├─ 🟣 複用｜驗證：CSRF 自訂 Header（X-Requested-With: MedHub）[共用: CsrfHeaderMiddleware] [01_02/D-04]
   ├─ 🟣 複用｜取值驗證：認證與權限守門（驗 PLATFORM Scope ＋ PLATFORM_OWNER_RESCUE）[共用: auth/guards.py] [01_02/D-03][01_02/D-06][01_02/D-12]
   ├─ 🟢 新增｜驗證：必填救援原因 reason（非空字串）[01_02/D-20]
   ├─ 🟢 新增｜取值驗證：查預設診所與目標 userId，驗證屬本診所、具 CLINIC_OWNER 且 is_active=True（StaffQueryService）[01_02/D-20][PRD 01 §2, E6]
   │  └─ 🟢 新增｜不符 → 400 TARGET_NOT_ACTIVE_OWNER [01_02/D-20][PRD 01 §2]
   ├─ 🟣 複用｜生成新 12 碼無混淆臨時密碼並於 thread pool 計算 Argon2id 雜湊 [共用: PasswordHasher] [01_02/D-17][01_02/D-02]
   ├─ 🟢 新增｜計算 rescue_expires_at = now() + RESCUE_PASSWORD_WINDOW_HOURS（預設 24h 保底）[01_02/D-20][01_02/D-15]
   ├─ 🟢 新增｜開啟單一 UnitOfWork 交易（防救援重設成功但稽核漏記）[01_02/D-20][01_01/D-12]
   │  ├─ 🟢 新增｜更新 password_hash、設 must_change_password=True、寫入 password_rescue_expires_at（ResetOwnerPasswordForRescueUseCase）[01_02/D-20][01_02/D-15]
   │  └─ 🟣 複用｜同交易寫入高敏感 PLATFORM_OWNER_RESCUED 稽核（帶 clinic_id、target_is_clinic_owner=True、reason、rescueExpiresAt，絕不記明文密碼）[共用: WriteAuditLogUseCase] [01_02/D-20][PRD 01 §2, §4.6 #1, E6]
   ├─ 🟣 複用｜交易提交後撤銷該負責人所有舊裝置 Redis Session（防遺失卡或舊工作階段遭濫用）[共用: RevokeAllUserSessionsUseCase] [01_02/D-20][01_02/D-24]
   └─ 🟢 新增｜回傳 200 RescueClinicOwnerResponseDto（含僅顯示一次之 temporaryPassword 與 rescueExpiresAt，camelCase）[01_02/D-17][01_02/D-20][01_01/D-06]
```

---

### 14｜GET /api/v1/audit-logs — 唯讀查詢安全稽核紀錄（🟢 新增｜✅ `01_02` 實作核實）
- **操作位置**：安全稽核唯讀查詢頁 `/audit-logs`（`apps/web/src/features/audit/pages/AuditLogsPage.tsx`）載入或篩選查詢
- **真實入口**：`GET /api/v1/audit-logs`（`modules/audit/controllers/audit_controller.py` → `list_audit_logs_query_use_case.py` → `AuditQueryService` → `AuditRepository`）
- **輸入／回傳摘要**：Query 參數 `from`、`to`、`actorUserId`、`eventType`、`page`（預設 1）、`pageSize`（預設 20、上限 100）；回傳 `200` + `AuditLogListResponseDto`；無權限角色回 `403 FORBIDDEN`。
- **快取／外部副作用**：唯讀分頁查詢 PostgreSQL `audit_logs`（`AuditRepository` 嚴禁實作 UPDATE / DELETE），無寫入副作用。

```text
操作位置：安全稽核唯讀查詢頁 /audit-logs 載入或篩選查詢
└─ 🟢 新增｜GET /api/v1/audit-logs（限 CLINIC Scope ＋ AUDIT_READ_ALL 或 AUDIT_READ_STAFF，受 E12 保護）[01_02/D-16][01_02/D-06][01_02/D-14][PRD 01 §4.6]
   ├─ 🟣 複用｜取值：讀取或生成 Trace ID [共用: TraceIdMiddleware] [01_01/D-03]
   ├─ 🟣 複用｜取值驗證：標準認證與權限守門（驗 Session、啟停、mustChangePassword=False、CLINIC Scope 及任一稽核查閱權限）[共用: auth/guards.py] [01_02/D-03][01_02/D-06][01_02/D-12][01_02/D-14]
   │  └─ 🟢 新增｜不具稽核權限（醫師／護理／藥師／櫃檯或平台管理員）→ 403 FORBIDDEN [01_02/D-16][01_02/D-06][PRD 01 §4.6]
   ├─ 🟢 新增｜驗證：篩選與分頁參數（from/to 時間區間、actorUserId、eventType StrEnum、page >= 1、pageSize 1～100）[01_02/D-31][01_01/D-07][PRD 01 §4.6]
   ├─ 🟢 新增｜判定角色可見範圍旗標（ListAuditLogsQueryUseCase）[01_02/D-16][PRD 01 §2, §4.6, E2]
   │  ├─ 🟢 新增｜具 AUDIT_READ_ALL（診所負責人）→ 查本診所全部稽核（含平台開通／救援紀錄）[01_02/D-16][01_02/D-30][PRD 01 §2, §4.6]
   │  └─ 🟢 新增｜僅具 AUDIT_READ_STAFF（診所管理員）→ SQL WHERE 強制排除 actor_scope='PLATFORM'、高權限政策異動及 target_is_clinic_owner=True 紀錄 [01_02/D-16][PRD 01 §2, §4.6, E2]
   ├─ 🟢 新增｜取值：唯讀查詢 audit_logs 總筆數與分頁清單（AuditRepository 嚴禁 UPDATE/DELETE，依 created_at DESC 排序）[01_02/D-16][01_02/D-31][PRD 01 §4.6]
   └─ 🟢 新增｜回傳 200 AuditLogListResponseDto（items、total、page、pageSize，camelCase）[01_02/D-31][01_02/D-16][01_01/D-06]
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
