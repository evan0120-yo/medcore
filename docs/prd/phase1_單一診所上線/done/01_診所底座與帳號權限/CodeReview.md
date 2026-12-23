# 01：診所底座與帳號權限 — Code Review

- **所屬 PRD**：[01_診所底座與帳號權限](./01_診所底座與帳號權限.md)
- **核實狀態**：`📝 設計基準版（01_01 已對照固定版本程式碼實作核實；01_02 設計基準審查中［已完成第 3/6 批：API 02～09］；01_03 待後續審查補入）`
- **已收錄開發任務包**：`01_01`（✅ 實作核實完成）、`01_02`（📝 設計基準審查中：第 3/6 批完成；`01_03` 待後續審查補入）
- **最新更新日期**：2026-12-23
- **同步至 `docs/api-state/專案API現況.md` 狀態**：⏳ 尚未同步（待實作核實、審查 OK 且提測通過後由 `sync-docs` 手動同步）

---

## 0. 設計基準樹差異與文件／決策體檢（最高優先顯示）

- **`01_01`（✅ 已實作核實）**：
  - **相對設計基準樹有無改動**：`無改動（100% 依原定設計基準樹實作）`
  - **開發文件.md / 決策紀錄.md 是否於實作期異動**：否
  - **未審核決策**：無（`01_01/D-01` ～ `01_01/D-24` 共 24 條皆為 `✅ 已審核`）
- **`01_02`（📝 設計基準審查中）**：
  - **相對設計基準樹有無改動**：`尚待完成全部 6 批設計審查並進入 coding-loop 實作核實`
  - **目前審查進度**：已完成第 3/6 批（API `02`～`09`）與跨期演進戰略，共 20 條決策（`01_02/D-02`～`D-06`、`D-10`～`D-15`、`D-19`、`D-21`～`D-28`）已翻為 `✅ 已審核`；其餘 8 條維持 `⏳ 未審核` 待第 4～6 批逐點審查。

---

## 1. 總覽與業務分類清單

建立 MedHub 大 Phase 1 專案骨架、前後端共用底座、OpenAPI 契約同步、全 Docker 雙環境（`01_01` 已完成），以及診所雙軌認證、語意化權限、平台開通救援與安全稽核（`01_02` 設計基準審查中；後續 `01_03` 新增之業務 API 將隨審查陸續補齊於本清單）。

### 系統底座 → 系統健康檢查與聯調
- `01｜GET /api/v1/health`｜系統健康檢查｜需求依據：`01_01 開發文件 §API #1`｜燈號：`🟢 新增`（✅ `01_01` 實作核實）

### 身分認證 → 診所雙軌登入（`01_02` 📝 設計基準版）
- `02｜GET /api/v1/auth/login-options`｜取得診所登入選項與預設語系｜需求依據：`01_02 開發文件 §API #1`｜燈號：`🟢 新增`
- `03｜POST /api/v1/auth/login/password`｜診所帳號密碼登入（含 E6 救援通道）｜需求依據：`01_02 開發文件 §API #2`｜燈號：`🟢 新增`
- `04｜POST /api/v1/auth/login/badge`｜診所員工卡純刷卡登入｜需求依據：`01_02 開發文件 §API #3`｜燈號：`🟢 新增`

### 身分認證 → 認證守門、個人資訊與多裝置登出（`01_02` 📝 設計基準版）
- `05｜GET /api/v1/auth/me`｜取得目前登入者資訊與權限上下文（含共用認證守門）｜需求依據：`01_02 開發文件 §API #6`｜燈號：`🟢 新增`
- `06｜POST /api/v1/auth/logout`｜單裝置登出｜需求依據：`01_02 開發文件 §API #4`｜燈號：`🟢 新增`
- `07｜POST /api/v1/auth/logout-all`｜一鍵登出全部裝置｜需求依據：`01_02 開發文件 §API #5`｜燈號：`🟢 新增`

### 個人設定 → 密碼變更與介面語系偏好（`01_02` 📝 設計基準版）
- `08｜POST /api/v1/me/change-password`｜自行／首登強制改密（含 Session 輪換）｜需求依據：`01_02 開發文件 §API #7`｜燈號：`🟢 新增`
- `09｜PATCH /api/v1/me/locale`｜更新個人介面語系偏好｜需求依據：`01_02 開發文件 §API #8`｜燈號：`🟢 新增`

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

### 02｜GET /api/v1/auth/login-options — 取得診所登入選項與預設語系（🟢 新增｜📝 `01_02` 設計基準）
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

### 03｜POST /api/v1/auth/login/password — 診所帳號密碼登入（🟢 新增｜📝 `01_02` 設計基準）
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

### 04｜POST /api/v1/auth/login/badge — 診所員工卡純刷卡登入（🟢 新增｜📝 `01_02` 設計基準）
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

### 05｜GET /api/v1/auth/me — 取得目前登入者資訊與權限上下文（🟢 新增｜📝 `01_02` 設計基準）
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

### 06｜POST /api/v1/auth/logout — 單裝置登出（🟢 新增｜📝 `01_02` 設計基準）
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

### 07｜POST /api/v1/auth/logout-all — 一鍵登出全部裝置（🟢 新增｜📝 `01_02` 設計基準）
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

### 08｜POST /api/v1/me/change-password — 自行／首登強制改密（🟢 新增｜📝 `01_02` 設計基準）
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

### 09｜PATCH /api/v1/me/locale — 更新個人介面語系偏好（🟢 新增｜📝 `01_02` 設計基準）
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

## 4. Schema 變更樹

- **`01_01`（✅ 已實作核實）**：無業務資料表結構變更；僅建置 `Base.metadata` 統一約束命名規則（`ix`/`uq`/`ck`/`fk`/`pk`）與 Alembic 空白基線 `apps/api/alembic/versions/0001_init_baseline.py` `[01_01/D-13]`。
- **`01_02`（📝 設計基準審查中）**：待第 6 批（Schema 與純共用底座）審查通過後補齊 `0002_auth_staff_clinic_audit.py` 完整 Schema 變更樹（`clinics`、`users`、`user_roles`、`user_credentials`、`audit_logs`）。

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
- **`01_02`**：*（待設計審查定案、進 `pending` 並由 `coding-loop` 完成閉環實測後補齊）*
