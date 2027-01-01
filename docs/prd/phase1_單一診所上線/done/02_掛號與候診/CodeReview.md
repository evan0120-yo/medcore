# 02：掛號與候診 — Code Review

- **所屬 PRD**：[02_掛號與候診](./02_掛號與候診.md)
- **核實狀態**：`✅ 實作核實版（02_01 已對照固定版本程式碼與真實瀏覽器 18 條 TC 驗證；02_02～02_04 尚待後續包累加）`
- **已收錄開發任務包**：`02_01`（✅ 實作核實版，停於 `feat/02_01` 未提交 diff 待掃碼驗收）
- **最新更新日期**：2027-01-01
- **同步至 `docs/api-state/專案API現況.md` 狀態**：⏳ 尚未同步（待整份 PRD 02 全四包完成、審查 HTML 驗收 OK 後由 `sync-docs` 手動同步）

---

## 0. 設計基準樹差異與文件／決策體檢（最高優先顯示）

- **`02_01`（✅ 實作核實版）**：
  - **相對設計基準樹有無改動**：**業務邏輯樹零改動（12 支 API 全部 100% 依設計基準樹實作）**；僅有 1 項純技術套件長度微調：
    - Migration 檔名維持 `apps/api/alembic/versions/0004_patient_clinical_and_clinic_policies.py`，檔內 Alembic `revision` 字串由 `0004_patient_clinical_and_clinic_policies`（41 字元）微調為 **`0004_patient_clinical_policies`**（30 字元），原因為 Alembic 內建 `alembic_version.version_num` 欄位上限為 `VARCHAR(32)`（於真實 PostgreSQL 16 實測攔截修正，不影響任何業務邏輯與資料表設計）。
  - **開發文件.md 是否於實作期異動**：僅依 `coding-loop` 規範更新頂部 `## 開發與自測追蹤清單` 狀態欄（`⬜ 待開發 → ✅ 已實作待自測 → ✅ 自測通過`）與 `T-01` revision 備註，未更動任何業務需求與 API 規格。
  - **決策紀錄.md 是否於實作期異動**：否（0 異動）。
  - **測試案例.md 是否於實作期異動**：僅依 `coding-loop` 規範填入 18 條 `02_01` TC 的 `✅ 通過` 實測事實與其餘 46 條 `02_02～02_04` 的 `⏭️ 待後續包` 狀態，未改動任何測試步驟或預期結果。
  - **仍為 `⏳ 未審核` 之決策條目清單**：無（本範圍 `02_01/D-01` ～ `02_01/D-11` 共 **11/11 條皆為 `✅ 已審核`**）。

---

## 1. 總覽與業務分類清單

完成 PRD `02_掛號與候診` 第 1 包（`02_01`）共 **12 支 API**（4 支診所設定擴充 ＋ 8 支病人主檔與臨床背景全新 API）、Migration `0004` 與對應前後端介面及 18 條真實瀏覽器 TC 全量自測。

### 診所設定 → 表單欄位規則與高權限政策開關擴充（`02_01`）
- `01｜GET /api/v1/clinic/field-settings`｜取得表單欄位顯示／必填規則（擴充 `PATIENT` 10 欄＋鎖定 3 欄＋臨床唯讀權限）｜需求依據：`02_01 開發文件 §API #1`｜燈號：`🟡 修改`
- `02｜PUT /api/v1/clinic/field-settings`｜整批更新表單欄位規則（擴充 `PATIENT` 10 欄＋矛盾組合嚴格回 `400`）｜需求依據：`02_01 開發文件 §API #2`｜燈號：`🟡 修改`
- `03｜GET /api/v1/clinic/policies`｜取得高權限政策開關（擴充門診狀態機模式與醫師覆寫 Vital Signs 開關）｜需求依據：`02_01 開發文件 §API #3`｜燈號：`🟡 修改`
- `04｜PATCH /api/v1/clinic/policies`｜更新高權限政策開關（擴充 2 項門診／臨床政策＋前後值稽核）｜需求依據：`02_01 開發文件 §API #4`｜燈號：`🟡 修改`

### 病人主檔與臨床背景 → 五條件快查、防窺詳情與建檔編輯（`02_01`）
- `05｜GET /api/v1/patients`｜病人五條件模糊快查與分頁列表（僅露防窺布林 `hasClinicalAlert`）｜需求依據：`02_01 開發文件 §API #5`｜燈號：`🟢 新增`
- `06｜GET /api/v1/patients/{patientId}`｜取得單一病人行政詳情與防窺摘要（附動態欄位規則與能力顯隱旗標）｜需求依據：`02_01 開發文件 §API #6`｜燈號：`🟢 新增`
- `07｜POST /api/v1/patients`｜初診病人建檔（`P` 病歷號原子配號＋非本國籍／無健保友善＋E1/E2 三層防重檔）｜需求依據：`02_01 開發文件 §API #7`｜燈號：`🟢 新增`
- `08｜PATCH /api/v1/patients/{patientId}`｜編輯既有病人行政基本資料（病歷號終身唯讀、無任何刪除端點）｜需求依據：`02_01 開發文件 §API #8`｜燈號：`🟢 新增`

### 病人主檔與臨床背景 → 初診健康背景、他院用藥與防窺過敏史（`02_01`）
- `09｜GET /api/v1/patients/{patientId}/clinical-background`｜取得初診健康背景與多筆他院用藥（本院隔離）｜需求依據：`02_01 開發文件 §API #9`｜燈號：`🟢 新增`
- `10｜PUT /api/v1/patients/{patientId}/clinical-background`｜更新初診健康背景與維護多筆他院用藥（軟停用留痕）｜需求依據：`02_01 開發文件 §API #10`｜燈號：`🟢 新增`
- `11｜GET /api/v1/patients/{patientId}/allergies`｜點擊防窺 `⚠️` 展開過敏史、重大註記與異動留痕（`ALLERGY_READ` 控權）｜需求依據：`02_01 開發文件 §API #11`｜燈號：`🟢 新增`
- `12｜PUT /api/v1/patients/{patientId}/allergies`｜直接維護過敏史三態、軟解除過敏項與重大註記（臨床專屬留痕＋行政稽核零明文）｜需求依據：`02_01 開發文件 §API #12`｜燈號：`🟢 新增`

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

### 01｜GET /api/v1/clinic/field-settings — 取得後台表單欄位顯示／必填規則（🟡 修改｜✅ `02_01` 實作核實版）
- **操作位置**：診所負責人開 `/clinic/settings` Tab 2，或櫃檯／護理師／醫師／藥師開 `/patients` 載入病人動態欄位規則
- **真實入口**：`GET /api/v1/clinic/field-settings`（`modules/clinic/controllers/clinic_controller.py` → `get_clinic_field_settings_query_use_case.py` → `ClinicQueryService`）
- **輸入／回傳摘要**：無請求參數；回傳 `200 ClinicFieldSettingsResponseDto`（新增 `lockedPatientFields` 3 欄＋`patientFields` 10 欄）。
- **快取／外部副作用**：唯讀查詢 PostgreSQL，無寫入副作用。

```text
操作位置：/clinic/settings Tab 2 或 /patients 載入病人動態欄位規則
├─ 🟣 複用｜[Middleware] 取值：讀取或生成請求 Trace ID 並寫入回應 X-Trace-Id [共用: TraceIdMiddleware] [01_01/D-03]
├─ 🟣 複用｜[Guard] 取值驗證：權限守門（任一即可）[共用: require_permissions] [01_02/D-06][01_03/D-05]
│  └─ 🟡 修改｜放寬任一權限白名單：新增 PATIENT_READ / PATIENT_MANAGE / CLINICAL_BACKGROUND_EDIT 唯讀查詢 [02_01/D-08]
└─ ⚪ 沿用｜[Controller] GET /api/v1/clinic/field-settings [clinic]（轉交 GetClinicFieldSettingsQueryUseCase）[PRD 01 §4.1][PRD 02 §4.1]
   ├─ ⚪ 沿用｜[UseCase] 驗證：UseCase 層防衛性檢查 auth_context.clinic_id 不可為 None（缺漏拋 403 FORBIDDEN）[01_03/D-16]
   └─ 🟣 複用｜[UseCase] 取值：查詢表單欄位規則並回傳 200 [共用: ClinicQueryService.get_field_settings] [01_03/D-01][01_03/D-05][01_01/D-06]
      └─ 🟡 修改｜擴充查詢為 20 欄（新增 PATIENT 10 欄缺漏補預設＋lockedPatientFields 3 欄鎖定清單）[02_01/D-08]
```

### 02｜PUT /api/v1/clinic/field-settings — 整批更新預置擴充欄位顯示／必填規則（🟡 修改｜✅ `02_01` 實作核實版）
- **操作位置**：診所負責人於 `/clinic/settings` Tab 2 送出儲存欄位顯示／必填規則
- **真實入口**：`PUT /api/v1/clinic/field-settings`（`modules/clinic/controllers/clinic_controller.py` → `update_clinic_field_settings_use_case.py` → `ClinicCommandService` / `WriteAuditLogUseCase`）
- **輸入／回傳摘要**：`UpdateClinicFieldSettingsRequestDto`（支援 `CLINIC / STAFF / PATIENT` 20 欄白名單；`isVisible=false` 且必填／必填角色非空回 `400`）→ `200 ClinicFieldSettingsResponseDto`。
- **快取／外部副作用**：整批 Upsert `clinic_field_settings`，同交易寫入 `CLINIC_FIELD_SETTINGS_UPDATED` 安全稽核（僅負責人可查）。

```text
操作位置：診所負責人於 /clinic/settings Tab 2 送出儲存欄位顯示／必填規則
├─ 🟣 複用｜[Middleware] 取值：讀取或生成請求 Trace ID 並寫入回應 X-Trace-Id [共用: TraceIdMiddleware] [01_01/D-03]
├─ 🟣 複用｜[Middleware] 驗證：CSRF 自訂 Header（X-Requested-With: MedHub，缺漏回 403）[共用: CsrfHeaderMiddleware] [01_02/D-04]
├─ 🟣 複用｜[Guard] 取值驗證：認證與權限守門（CLINIC_PROFILE_MANAGE，僅負責人可改）[共用: require_permissions] [01_02/D-06][PRD 01 §2][PRD 02 §2]
└─ ⚪ 沿用｜[Controller] PUT /api/v1/clinic/field-settings [clinic]（轉交 UpdateClinicFieldSettingsUseCase）[PRD 01 §4.1][PRD 02 §4.1]
   ├─ ⚪ 沿用｜[UseCase] 驗證：UseCase 層防衛性檢查 auth_context.clinic_id 不可為 None（缺漏拋 403 FORBIDDEN）[01_03/D-16]
   ├─ 🟡 修改｜[UseCase] 驗證：呼叫 normalize_and_validate_field_settings_items 檢核 20 欄白名單、管藥規則與隱藏矛盾嚴格阻擋 [02_01/D-08]
   │  ├─ 🟡 修改｜[Service] 驗證：逐筆檢核 (scope, field_key) 屬 20 欄受管白名單（新增 PATIENT 10 欄；核心鎖定 10 欄禁改 → 400 FIELD_SETTING_RULE_VIOLATION）[02_01/D-08][01_03/D-01]
   │  ├─ ⚪ 沿用｜[Service] 驗證：檢核管藥執照（ALWAYS_OPTIONAL）禁設必填或必填角色，且一般 BOOLEAN 欄禁傳非空 required_roles（400）[01_03/D-01][01_03/D-05]
   │  ├─ 🟡 修改｜[Service] 驗證：凡 isVisible=False 且（isRequired=True 或 requiredRoles 非空）嚴格拋 400 FIELD_SETTING_RULE_VIOLATION（對齊 TC-007）[02_01/D-08]
   │  └─ ⚪ 沿用｜[Service] 依欄位模式組裝正規化 Upsert 列並回傳 [01_03/D-01][01_03/D-05]
   ├─ 🟡 修改｜[UseCase] 開啟單一 UnitOfWork 交易，呼叫 ClinicCommandService.update_field_settings [02_01/D-08][01_01/D-12]
   │  ├─ 🟡 修改｜[Service] 取值：讀取既有 20 欄規則並產出稽核用 before_data（含 patientFields）[02_01/D-08][01_03/D-14]
   │  └─ 🟡 修改｜[Service] 整批 Upsert 至 clinic_field_settings（由 DB CHECK 雙重把關），產出 after_data（含 patientFields）並回傳 DTO [02_01/D-08][01_03/D-14]
   ├─ 🟣 複用｜[UseCase] 同交易寫入高敏感 CLINIC_FIELD_SETTINGS_UPDATED 安全稽核（僅負責人可見）[共用: WriteAuditLogUseCase] [01_03/D-14][01_02/D-16]
   └─ ⚪ 沿用｜[UseCase] 提交交易並回傳 200 最新 ClinicFieldSettingsResponseDto（camelCase）[01_03/D-05][01_01/D-06]
```

### 03｜GET /api/v1/clinic/policies — 取得高權限政策開關與防鎖死安全指標（🟡 修改｜✅ `02_01` 實作核實版）
- **操作位置**：診所負責人開啟 `/clinic/settings` Tab 3 高權限政策開關（管理員完全不可見）
- **真實入口**：`GET /api/v1/clinic/policies`（`modules/clinic/controllers/clinic_controller.py` → `get_clinic_policies_query_use_case.py` → `ClinicQueryService` / `StaffQueryService`）
- **輸入／回傳摘要**：無請求參數；回傳 `200 ClinicPoliciesResponseDto`（新增 `outpatientWorkflowMode`、`allowDoctorEditVitalSigns`）。
- **快取／外部副作用**：唯讀查詢 PostgreSQL，無寫入副作用。

```text
操作位置：診所負責人開啟 /clinic/settings（Tab 3 高權限政策開關）
├─ 🟣 複用｜[Middleware] 取值：讀取或生成請求 Trace ID 並寫入回應 X-Trace-Id [共用: TraceIdMiddleware] [01_01/D-03]
├─ 🟣 複用｜[Guard] 取值驗證：認證與權限守門（CLINIC_POLICY_MANAGE，管理員直回 403）[共用: require_permissions] [01_02/D-06][PRD 01 §4.2][PRD 02 §2]
└─ ⚪ 沿用｜[Controller] GET /api/v1/clinic/policies [clinic]（轉交 GetClinicPoliciesQueryUseCase）[PRD 01 §4.2][PRD 02 §2]
   ├─ ⚪ 沿用｜[UseCase] 驗證：UseCase 層防衛性檢查 auth_context.clinic_id 不可為 None（缺漏拋 403 FORBIDDEN）[01_03/D-16]
   ├─ 🟡 修改｜[UseCase] 取值：讀取本診所政策開關快照（ClinicQueryService.get_policy_snapshot 擴充 outpatientWorkflowMode 與 allowDoctorEditVitalSigns）[02_01/D-09][01_03/D-03]
   ├─ ⚪ 沿用｜[UseCase] 取值：跨 Boundary 統計本診所有效 CLINIC_OWNER 總數（activeOwnerCount）[01_03/D-03]
   ├─ 🟣 複用｜[UseCase] 取值：跨 Boundary 統計已綁員工卡之有效負責人人數（E4 安全指標）[共用: StaffQueryService.count_active_badged_owners] [01_03/D-03]
   └─ 🟡 修改｜[UseCase] 組裝回傳 200 ClinicPoliciesResponseDto（含 2 項門診／臨床政策開關與原防鎖死輔助指標）[02_01/D-09][01_01/D-06]
```

### 04｜PATCH /api/v1/clinic/policies — 更新高權限政策開關（🟡 修改｜✅ `02_01` 實作核實版）
- **操作位置**：診所負責人於 `/clinic/settings` Tab 3 變更政策開關並送出儲存
- **真實入口**：`PATCH /api/v1/clinic/policies`（`modules/clinic/controllers/clinic_controller.py` → `update_clinic_policies_use_case.py` → `LockClinicUseCase` / `StaffQueryService` / `ClinicCommandService` / `WriteAuditLogUseCase`）
- **輸入／回傳摘要**：`{ allowPasswordLogin, allowBadgeLogin, outpatientWorkflowMode?, allowDoctorEditVitalSigns? }` → `200 ClinicPoliciesResponseDto`。
- **快取／外部副作用**：於 `FOR UPDATE` 行鎖交易內更新 `clinics` 四項政策欄位，同交易寫入 `CLINIC_POLICY_UPDATED` 安全稽核（僅負責人可查）。

```text
操作位置：診所負責人於 /clinic/settings Tab 3 變更政策開關並儲存
├─ 🟣 複用｜[Middleware] 取值：讀取或生成請求 Trace ID 並寫入回應 X-Trace-Id [共用: TraceIdMiddleware] [01_01/D-03]
├─ 🟣 複用｜[Middleware] 驗證：CSRF 自訂 Header（X-Requested-With: MedHub，缺漏回 403）[共用: CsrfHeaderMiddleware] [01_02/D-04]
├─ 🟣 複用｜[Guard] 取值驗證：認證與權限守門（CLINIC_POLICY_MANAGE，僅負責人可改）[共用: require_permissions] [01_02/D-06][PRD 02 §2]
└─ ⚪ 沿用｜[Controller] PATCH /api/v1/clinic/policies [clinic]（轉交 UpdateClinicPoliciesUseCase）[PRD 01 §4.2][PRD 02 §4.4]
   ├─ ⚪ 沿用｜[UseCase] 驗證：UseCase 層防衛性檢查 auth_context.clinic_id 不可為 None（缺漏拋 403 FORBIDDEN）[01_03/D-16]
   ├─ 🟣 複用｜[UseCase] 開啟交易首句執行 LockClinicUseCase（SELECT clinics FOR UPDATE）取得診所排他行鎖 [共用: LockClinicUseCase] [01_03/D-03][01_03/D-06]
   ├─ ⚪ 沿用｜[UseCase] 驗證：驗證 E3（allowPasswordLogin 與 allowBadgeLogin 不可同時關閉 → 400）[PRD 01 E3]
   ├─ ⚪ 沿用｜[UseCase] 取值：同交易內跨 Boundary 統計本診所有效 CLINIC_OWNER 總數 [01_03/D-06]
   ├─ 🟣 複用｜[UseCase] 取值：同交易內跨 Boundary 查詢已綁員工卡之有效負責人人數 [共用: StaffQueryService.count_active_badged_owners] [01_03/D-06]
   ├─ 🟡 修改｜[UseCase] 呼叫 ClinicCommandService.validate_and_update_policies（補傳選填 outpatientWorkflowMode 與 allowDoctorEditVitalSigns）[02_01/D-09][01_03/D-06]
   │  ├─ ⚪ 沿用｜[Service] 驗證：Service 層二次檢核 E3／E4 與診所存在性（400 / 404）[01_03/D-06][01_03/D-17]
   │  └─ 🟡 修改｜[Service] 留存 4 項政策 before_data，更新 clinics 政策欄位（未傳之新政策維持現值）、產出 after_data 並組裝快照回傳 [02_01/D-09][01_03/D-14]
   ├─ 🟣 複用｜[UseCase] 同交易寫入高敏感 CLINIC_POLICY_UPDATED 安全稽核（僅負責人可查）[共用: WriteAuditLogUseCase] [01_03/D-14][01_02/D-16]
   └─ ⚪ 沿用｜[UseCase] 提交交易（原子釋放行鎖）並回傳 200 最新 ClinicPoliciesResponseDto（camelCase）[01_03/D-06][01_01/D-06]
```

### 05｜GET /api/v1/patients — 病人五條件模糊快查與分頁列表（🟢 新增｜✅ `02_01` 實作核實版）
- **操作位置**：`/patients` 病人列表與五條件模糊快查框（亦由 `02_03` 掛號頁共用 `PatientQuickSearchBar` 呼叫）
- **真實入口**：`GET /api/v1/patients`（`modules/patient/controllers/patient_controller.py` → `list_patients_query_use_case.py` → `PatientQueryService`）
- **輸入／回傳摘要**：Query `q?, page=1, pageSize=20 (<=100)` → `200 PatientListResponseDto`（行政摘要＋防窺布林 `hasClinicalAlert`，嚴禁曝光過敏與重大臨床註記明文）。
- **快取／外部副作用**：唯讀查詢 PostgreSQL，無寫入副作用。

```text
操作位置：/patients 列表與五條件模糊快查框（02_03 掛號頁共用）
├─ 🟣 複用｜[Middleware] 取值：讀取或生成請求 Trace ID 並寫入回應 X-Trace-Id [共用: TraceIdMiddleware] [01_01/D-03]
├─ 🟣 複用｜[Guard] 取值驗證：認證與權限守門（PATIENT_READ，CLINIC 層 6 角色預設皆有；PLATFORM 回 403）[共用: require_permissions] [01_02/D-06][PRD 02 §2]
└─ 🟢 新增｜[Controller] GET /api/v1/patients [patient]（擷取 q / page / pageSize，轉交 ListPatientsQueryUseCase）[PRD 02 §4.1 C]
   ├─ 🟢 新增｜[UseCase] 驗證：UseCase 層防衛性檢查 auth_context.clinic_id 不可為 None（缺漏拋 403 FORBIDDEN）[01_03/D-16]
   ├─ 🟢 新增｜[UseCase] 取值：trim 關鍵字並限制 pageSize<=100，呼叫 PatientQueryService.list_patients 執行五條件 ILIKE 模糊查詢（姓名／電話／證件號／YYYY-MM-DD 生日／病歷號）[02_01/D-10]
   │  └─ 🟢 新增｜[Service] 依 clinic_id 隔離分頁查詢，組裝 PatientSummaryDto 並計算防窺布林 hasClinicalAlert（嚴格不帶出過敏項目與重大註記明文）[02_01/D-06][02_01/D-10]
   └─ 🟢 新增｜[UseCase] 回傳 200 PatientListResponseDto（camelCase）[02_01/D-10][01_01/D-06]
```

### 06｜GET /api/v1/patients/{patientId} — 取得單一病人行政詳情與防窺摘要（🟢 新增｜✅ `02_01` 實作核實版）
- **操作位置**：點選病人進入 `/patients/:patientId` 病人詳情頁與抬頭列
- **真實入口**：`GET /api/v1/patients/{patientId}`（`modules/patient/controllers/patient_controller.py` → `get_patient_detail_query_use_case.py` → `PatientQueryService` / `ClinicQueryService`）
- **輸入／回傳摘要**：路徑 `patientId` → `200 PatientDetailResponseDto`（唯讀 `chartNo`、現行 `PATIENT` 欄位規則、防窺 `hasClinicalAlert` 與目前使用者能力顯隱旗標）；跨診所或查無回 `404`。
- **快取／外部副作用**：唯讀查詢 PostgreSQL，無寫入副作用。

```text
操作位置：/patients/:patientId 病人詳情頁與抬頭列載入
├─ 🟣 複用｜[Middleware] 取值：讀取或生成請求 Trace ID 並寫入回應 X-Trace-Id [共用: TraceIdMiddleware] [01_01/D-03]
├─ 🟣 複用｜[Guard] 取值驗證：認證與權限守門（PATIENT_READ，PLATFORM 回 403）[共用: require_permissions] [01_02/D-06][PRD 02 §2]
└─ 🟢 新增｜[Controller] GET /api/v1/patients/{patientId} [patient]（轉交 GetPatientDetailQueryUseCase）[PRD 02 §4.1]
   ├─ 🟢 新增｜[UseCase] 驗證：UseCase 層防衛性檢查 auth_context.clinic_id 不可為 None（缺漏拋 403 FORBIDDEN）[01_03/D-16]
   ├─ 🟢 新增｜[UseCase] 取值驗證：呼叫 PatientQueryService.get_patient_by_id 查本診所病人（跨診所或查無一律拋 404 RESOURCE_NOT_FOUND 隱藏存在性）[01_03/D-17][02_01/D-01]
   ├─ 🟣 複用｜[UseCase] 取值：跨查本診所現行 PATIENT 欄位顯示／必填規則供前端詳情表單渲染 [共用: ClinicQueryService.get_field_settings] [01_03/D-01][02_01/D-08]
   └─ 🟢 新增｜[UseCase] 依目前登入者語意化能力權限計算 canView/Edit 旗標，組裝防窺 PatientDetailResponseDto（僅露 hasClinicalAlert、絕無過敏明文）並回傳 200 [02_01/D-06][02_01/D-07][01_01/D-06]
```

### 07｜POST /api/v1/patients — 初診病人建檔（🟢 新增｜✅ `02_01` 實作核實版）
- **操作位置**：`/patients` 新增病人彈窗（`PatientFormDialog.tsx`，亦供 `02_03` 掛號頁共用）
- **真實入口**：`POST /api/v1/patients`（`modules/patient/controllers/patient_controller.py` → `create_patient_use_case.py` → `ClinicQueryService` / `PatientCommandService` / `WriteAuditLogUseCase`）
- **輸入／回傳摘要**：`CreatePatientRequestDto`（含選填 `confirmDuplicate=false`）→ `201 PatientDetailResponseDto`（含終身唯一 `chartNo`）；E1 重複證件回 `409 PATIENT_DUPLICATE_DOCUMENT`（附原病人摘要）；E2 無證件疑似重複回 `409 PATIENT_POTENTIAL_DUPLICATE`（附候選清單、不寫 DB）。
- **快取／外部副作用**：於單一交易內原子遞增 `clinic_chart_sequences`、寫入 `patients` 與 `PATIENT_CREATED` 安全稽核。

```text
操作位置：/patients 新增病人彈窗送出（02_03 掛號頁共用）
├─ 🟣 複用｜[Middleware] 取值：讀取或生成請求 Trace ID 並寫入回應 X-Trace-Id [共用: TraceIdMiddleware] [01_01/D-03]
├─ 🟣 複用｜[Middleware] 驗證：CSRF 自訂 Header（X-Requested-With: MedHub，缺漏回 403）[共用: CsrfHeaderMiddleware] [01_02/D-04]
├─ 🟣 複用｜[Guard] 取值驗證：認證與權限守門（PATIENT_MANAGE，預設負責人／管理員／櫃檯／醫師；純護／藥／平台 403）[共用: require_permissions] [01_02/D-06][PRD 02 §2]
└─ 🟢 新增｜[Controller] POST /api/v1/patients [patient]（驗證 CreatePatientRequestDto，轉交 CreatePatientUseCase，成功回 201）[PRD 02 §4.1]
   ├─ 🟢 新增｜[UseCase] 驗證：UseCase 層防衛性檢查 auth_context.clinic_id 不可為 None（缺漏拋 403 FORBIDDEN）[01_03/D-16]
   ├─ 🟣 複用｜[UseCase] 取值：跨查本診所最新 PATIENT 欄位規則 [共用: ClinicQueryService.get_field_settings] [01_03/D-01][02_01/D-08]
   ├─ 🟢 新增｜[UseCase] 驗證：呼叫 PatientCommandService.normalize_and_validate_input 驗證核心欄、動態行政必填、國際電話與證件格式 [02_01/D-04][02_01/D-08]
   │  ├─ 🟢 新增｜[Service] 驗證：驗核心 3 欄（name 1~200 外文相容 / gender TW Core 4 值 / birthDate<=today）與當下可見必填之行政 5 欄（缺漏 → 400 REQUIRED_FIELD_MISSING）[02_01/D-04][02_01/D-08]
   │  └─ 🟢 新增｜[Service] 驗證：驗國際電話字元集與證件正規化格式（NATIONAL_ID 10 碼＋檢查碼、RESIDENT_CERT 新舊制雙容、PASSPORT/ENTRY_PERMIT/OTHER 寬容長度、NONE 強制 idNumber=None → 400）[02_01/D-04]
   ├─ 🟢 新增｜[UseCase] 取值驗證：開啟單一 UnitOfWork 交易，呼叫 PatientCommandService.check_duplicates 執行第二／三層防重複建檔 [02_01/D-05][01_01/D-12]
   │  ├─ 🟢 新增｜[Service] 取值驗證：第二層硬阻擋（E1）— idType!=NONE 查同診所重複證件 → 命中拋 409 PATIENT_DUPLICATE_DOCUMENT（details 附 existingPatient 摘要）[02_01/D-05]
   │  └─ 🟢 新增｜[Service] 取值驗證：第三層軟警示（E2）— idType==NONE 且 confirmDuplicate=False 查同姓名+生日或同姓名+電話 → 命中不寫 DB 拋 409 PATIENT_POTENTIAL_DUPLICATE（details 附 candidates）[02_01/D-05]
   ├─ 🟢 新增｜[UseCase] 原子遞增 clinic_chart_sequences（BIGINT）配發終身唯一 P000001…（滿百萬自動延伸）並寫入 patients（捕捉併發 IntegrityError 兜底轉 409 PATIENT_DUPLICATE_DOCUMENT）[02_01/D-03][02_01/D-05]
   ├─ 🟣 複用｜[UseCase] 同交易寫入 PATIENT_CREATED 安全稽核（僅記 chartNo 與操作者，不含臨床細節）[共用: WriteAuditLogUseCase] [01_02/D-03][02_01/D-01]
   └─ 🟢 新增｜[UseCase] 提交交易並組裝回傳 201 PatientDetailResponseDto（附防窺摘要與最新欄位規則）[02_01/D-03][02_01/D-06][01_01/D-06]
```

### 08｜PATCH /api/v1/patients/{patientId} — 編輯既有病人行政基本資料（🟢 新增｜✅ `02_01` 實作核實版）
- **操作位置**：`/patients/:patientId` 病人詳情頁編輯行政基本資料並儲存（**全系統嚴格無 `DELETE /patients/{patientId}` 端點**）
- **真實入口**：`PATCH /api/v1/patients/{patientId}`（`modules/patient/controllers/patient_controller.py` → `update_patient_use_case.py` → `ClinicQueryService` / `PatientCommandService` / `WriteAuditLogUseCase`）
- **輸入／回傳摘要**：`UpdatePatientRequestDto`（嚴禁包含 `chartNo`）→ `200 PatientDetailResponseDto`；跨診所或查無回 `404`；改證件撞他人回 `409 PATIENT_DUPLICATE_DOCUMENT`。
- **快取／外部副作用**：更新 `patients` 行政欄位（病歷號終身唯讀不變）並同交易寫入 `PATIENT_UPDATED` 稽核。

```text
操作位置：/patients/:patientId 病人詳情頁儲存行政基本資料（嚴禁修改病歷號、無刪除端點）
├─ 🟣 複用｜[Middleware] 取值：讀取或生成請求 Trace ID 並寫入回應 X-Trace-Id [共用: TraceIdMiddleware] [01_01/D-03]
├─ 🟣 複用｜[Middleware] 驗證：CSRF 自訂 Header（X-Requested-With: MedHub，缺漏回 403）[共用: CsrfHeaderMiddleware] [01_02/D-04]
├─ 🟣 複用｜[Guard] 取值驗證：認證與權限守門（PATIENT_MANAGE，PLATFORM 回 403）[共用: require_permissions] [01_02/D-06][PRD 02 §2]
└─ 🟢 新增｜[Controller] PATCH /api/v1/patients/{patientId} [patient]（驗證 UpdatePatientRequestDto［不含 chartNo］，轉交 UpdatePatientUseCase）[PRD 02 §4.1][PRD 02 §6]
   ├─ 🟢 新增｜[UseCase] 驗證：UseCase 層防衛性檢查 auth_context.clinic_id 不可為 None（缺漏拋 403 FORBIDDEN）[01_03/D-16]
   ├─ 🟣 複用｜[UseCase] 取值：跨查本診所最新 PATIENT 欄位規則 [共用: ClinicQueryService.get_field_settings] [01_03/D-01][02_01/D-08]
   ├─ 🟢 新增｜[UseCase] 驗證：呼叫 PatientCommandService.normalize_and_validate_input 驗證核心 3 欄、動態行政 5 欄必填、電話與證件格式 [02_01/D-04][02_01/D-08]
   ├─ 🟢 新增｜[UseCase] 取值驗證：開啟單一 UnitOfWork 交易，查本診所目標病人（查無或跨診所拋 404）；若 idType!=NONE 檢核 E1 證件唯一（排除自己 id!=patientId → 409 PATIENT_DUPLICATE_DOCUMENT）[01_03/D-17][02_01/D-05][01_01/D-12]
   ├─ 🟢 新增｜[UseCase] 留存行政欄位 before_data，更新 patients 基本資料（chart_no 終身唯讀不異動）並產出 after_data [02_01/D-03]
   ├─ 🟣 複用｜[UseCase] 同交易寫入 PATIENT_UPDATED 安全稽核（僅記行政前後值，不含臨床細節）[共用: WriteAuditLogUseCase] [01_02/D-03][02_01/D-01]
   └─ 🟢 新增｜[UseCase] 提交交易並回傳 200 最新 PatientDetailResponseDto（camelCase）[02_01/D-03][01_01/D-06]
```

### 09｜GET /api/v1/patients/{patientId}/clinical-background — 取得初診健康背景與多筆他院用藥（🟢 新增｜✅ `02_01` 實作核實版）
- **操作位置**：`/patients/:patientId` 初診健康背景面板（亦供 `02_03` 掛號／`02_04` 候診側欄共用 `ClinicalBackgroundPanel` 呼叫）
- **真實入口**：`GET /api/v1/patients/{patientId}/clinical-background`（`modules/patient/controllers/patient_controller.py` → `get_patient_clinical_background_query_use_case.py` → `PatientQueryService` / `ClinicQueryService`）
- **輸入／回傳摘要**：路徑 `patientId` → `200 PatientClinicalBackgroundResponseDto`（4 文本欄＋`externalMedications` 多筆他院用藥＋健康背景 5 欄規則）；跨診所或查無回 `404`。
- **快取／外部副作用**：唯讀查詢本院 PostgreSQL，無寫入副作用。

```text
操作位置：/patients/:patientId（與 02_03/02_04 側欄）載入初診健康背景與他院用藥
├─ 🟣 複用｜[Middleware] 取值：讀取或生成請求 Trace ID 並寫入回應 X-Trace-Id [共用: TraceIdMiddleware] [01_01/D-03]
├─ 🟣 複用｜[Guard] 取值驗證：認證與權限守門（CLINICAL_BACKGROUND_EDIT 或 ENCOUNTER_READ；純行政櫃檯／管理員／平台 403）[共用: require_permissions] [01_02/D-06][02_01/D-07]
└─ 🟢 新增｜[Controller] GET /api/v1/patients/{patientId}/clinical-background [patient]（轉交 GetPatientClinicalBackgroundQueryUseCase）[PRD 02 §4.1 B]
   ├─ 🟢 新增｜[UseCase] 驗證：UseCase 層防衛性檢查 auth_context.clinic_id 不可為 None（缺漏拋 403 FORBIDDEN）[01_03/D-16]
   ├─ 🟢 新增｜[UseCase] 取值驗證：呼叫 PatientQueryService.get_clinical_background 驗本診所病人存在（404），載入 1:1 健康背景 4 文本欄與 1:N 他院用藥子表（本院 clinic_id 隔離）[01_03/D-17][02_01/D-01][02_01/D-02]
   ├─ 🟣 複用｜[UseCase] 取值：跨查本診所健康背景 5 欄最新顯示／必填規則 [共用: ClinicQueryService.get_field_settings] [01_03/D-01][02_01/D-08]
   └─ 🟢 新增｜[UseCase] 回傳 200 PatientClinicalBackgroundResponseDto（camelCase）[02_01/D-02][01_01/D-06]
```

### 10｜PUT /api/v1/patients/{patientId}/clinical-background — 更新初診健康背景與維護多筆他院用藥（🟢 新增｜✅ `02_01` 實作核實版）
- **操作位置**：醫／護（或負責人授權人員）於 `ClinicalBackgroundPanel` 儲存初診健康背景與他院用藥
- **真實入口**：`PUT /api/v1/patients/{patientId}/clinical-background`（`modules/patient/controllers/patient_controller.py` → `update_patient_clinical_background_use_case.py` → `ClinicQueryService` / `PatientClinicalBackgroundCommandService` / `WriteAuditLogUseCase`）
- **輸入／回傳摘要**：`UpdatePatientClinicalBackgroundRequestDto`（4 文本欄＋`externalMedications` 清單）→ `200 PatientClinicalBackgroundResponseDto`。
- **快取／外部副作用**：Upsert `patient_clinical_backgrounds`、同步 `patient_external_medications`（移出舊項軟停用 `is_active=False`），同交易寫入不含病史明文之 `PATIENT_CLINICAL_BACKGROUND_UPDATED` 安全稽核。

```text
操作位置：ClinicalBackgroundPanel 送出儲存初診健康背景與他院用藥
├─ 🟣 複用｜[Middleware] 取值：讀取或生成請求 Trace ID 並寫入回應 X-Trace-Id [共用: TraceIdMiddleware] [01_01/D-03]
├─ 🟣 複用｜[Middleware] 驗證：CSRF 自訂 Header（X-Requested-With: MedHub，缺漏回 403）[共用: CsrfHeaderMiddleware] [01_02/D-04]
├─ 🟣 複用｜[Guard] 取值驗證：認證與權限守門（CLINICAL_BACKGROUND_EDIT，純櫃檯／藥師預設 403）[共用: require_permissions] [01_02/D-06][02_01/D-07]
└─ 🟢 新增｜[Controller] PUT /api/v1/patients/{patientId}/clinical-background [patient]（轉交 UpdatePatientClinicalBackgroundUseCase）[PRD 02 §4.1 B]
   ├─ 🟢 新增｜[UseCase] 驗證：UseCase 層防衛性檢查 auth_context.clinic_id 不可為 None（缺漏拋 403 FORBIDDEN）[01_03/D-16]
   ├─ 🟣 複用｜[UseCase] 取值：跨查本診所健康背景 5 欄最新顯示／必填規則 [共用: ClinicQueryService.get_field_settings] [01_03/D-01][02_01/D-08]
   ├─ 🟢 新增｜[UseCase] 驗證：呼叫 PatientClinicalBackgroundCommandService.normalize_and_validate 清理 4 文本欄與他院用藥（每筆驗 medicationText 非空、預設 source_type=PATIENT_REPORTED）並依現行規則檢核必填（400 REQUIRED_FIELD_MISSING）[02_01/D-02][02_01/D-08]
   ├─ 🟢 新增｜[UseCase] 開啟單一 UnitOfWork 交易：驗本診所病人存在（404）→ Upsert patient_clinical_backgrounds ＋ 同步 patient_external_medications（增改有效項；未列舊項軟標 is_active=False 留痕，絕不跨診所直連）[01_03/D-17][02_01/D-02][01_01/D-12]
   ├─ 🟣 複用｜[UseCase] 同交易寫入 PATIENT_CLINICAL_BACKGROUND_UPDATED 安全稽核（僅記隱私安全摘要：patientId、chartNo 與變更計數，絕不曝光病史明文）[共用: WriteAuditLogUseCase] [01_02/D-03][02_01/D-06]
   └─ 🟢 新增｜[UseCase] 提交交易並回傳 200 最新 PatientClinicalBackgroundResponseDto（camelCase）[02_01/D-02][01_01/D-06]
```

### 11｜GET /api/v1/patients/{patientId}/allergies — 點擊防窺 `⚠️` 展開過敏史、重大註記與留痕（🟢 新增｜✅ `02_01` 實作核實版）
- **操作位置**：點擊病人列表／抬頭列（以及 `02_03`/`02_04` 掛號與候診清單）的 `⚠️` 驚嘆號展開 `AllergyDrawer`
- **真實入口**：`GET /api/v1/patients/{patientId}/allergies`（`modules/patient/controllers/patient_controller.py` → `get_patient_allergies_query_use_case.py` → `PatientQueryService`）
- **輸入／回傳摘要**：路徑 `patientId` → `200 PatientAllergyDetailResponseDto`（三態、`majorClinicalNotes`、`activeItems`、`removedItems`、`logs` 留痕時間軸、`canEdit`）；跨診所或查無回 `404`。
- **快取／外部副作用**：唯讀查詢 PostgreSQL，無寫入副作用。

```text
操作位置：主動點擊防窺 ⚠️ 按鈕展開過敏史抽屜（AllergyDrawer）
├─ 🟣 複用｜[Middleware] 取值：讀取或生成請求 Trace ID 並寫入回應 X-Trace-Id [共用: TraceIdMiddleware] [01_01/D-03]
├─ 🟣 複用｜[Guard] 取值驗證：認證與權限守門（ALLERGY_READ 或 ALLERGY_EDIT；未授權純櫃檯／管理員／平台 403）[共用: require_permissions] [01_02/D-06][02_01/D-07]
└─ 🟢 新增｜[Controller] GET /api/v1/patients/{patientId}/allergies [patient]（轉交 GetPatientAllergiesQueryUseCase）[PRD 02 §4.1 B]
   ├─ 🟢 新增｜[UseCase] 驗證：UseCase 層防衛性檢查 auth_context.clinic_id 不可為 None（缺漏拋 403 FORBIDDEN）[01_03/D-16]
   ├─ 🟢 新增｜[UseCase] 取值驗證：呼叫 PatientQueryService.get_allergy_detail 驗本診所病人存在（404），載入三態、重大臨床註記、activeItems、已軟解除 removedItems 與專屬留痕 logs（時間倒序）[01_03/D-17][02_01/D-06]
   └─ 🟢 新增｜[UseCase] 依目前登入者是否具 ALLERGY_EDIT 標記 canEdit，回傳 200 PatientAllergyDetailResponseDto（camelCase）[02_01/D-07][02_01/D-06][01_01/D-06]
```

### 12｜PUT /api/v1/patients/{patientId}/allergies — 直接維護過敏史三態、軟解除過敏項與重大註記（🟢 新增｜✅ `02_01` 實作核實版）
- **操作位置**：醫／護／藥於 `AllergyDrawer` 直接維護過敏史三態、新增／編輯／解除過敏項與重大臨床註記並儲存
- **真實入口**：`PUT /api/v1/patients/{patientId}/allergies`（`modules/patient/controllers/patient_controller.py` → `update_patient_allergies_use_case.py` → `PatientAllergyCommandService` / `WriteAuditLogUseCase`）
- **輸入／回傳摘要**：`UpdatePatientAllergiesRequestDto`（`allergyStatus`、`majorClinicalNotes`、`items`、`removals`）→ `200 PatientAllergyDetailResponseDto`。
- **快取／外部副作用**：更新 `patients` 過敏三態與重大註記、增改／軟解除 `patient_allergies`（`REMOVED` 禁物理刪除）、寫入 `patient_allergy_logs` 完整前後快照，並同交易寫入不含臨床明文之 `PATIENT_ALLERGY_UPDATED` 安全稽核。

```text
操作位置：AllergyDrawer 直接儲存過敏史三態、過敏項（含軟解除）與重大臨床註記
├─ 🟣 複用｜[Middleware] 取值：讀取或生成請求 Trace ID 並寫入回應 X-Trace-Id [共用: TraceIdMiddleware] [01_01/D-03]
├─ 🟣 複用｜[Middleware] 驗證：CSRF 自訂 Header（X-Requested-With: MedHub，缺漏回 403）[共用: CsrfHeaderMiddleware] [01_02/D-04]
├─ 🟣 複用｜[Guard] 取值驗證：認證與權限守門（ALLERGY_EDIT，純櫃檯與僅 ALLERGY_READ 皆 403）[共用: require_permissions] [01_02/D-06][02_01/D-07]
└─ 🟢 新增｜[Controller] PUT /api/v1/patients/{patientId}/allergies [patient]（轉交 UpdatePatientAllergiesUseCase）[PRD 02 §4.1 B]
   ├─ 🟢 新增｜[UseCase] 驗證：UseCase 層防衛性檢查 auth_context.clinic_id 不可為 None（缺漏拋 403 FORBIDDEN）[01_03/D-16]
   ├─ 🟢 新增｜[UseCase] 驗證：呼叫 PatientAllergyCommandService.validate_and_normalize 驗證三態與項目一致性（HAS_ALLERGY 至少 1 筆 → 400 ALLERGY_ITEMS_REQUIRED；NKDA/NOT_ASSESSED 禁傳有效項 → 400 ALLERGY_STATUS_CONFLICT）[02_01/D-06]
   ├─ 🟢 新增｜[UseCase] 開啟單一 UnitOfWork 交易：查本診所病人與既有項目（404）→ 擷取 before_snapshot → 更新三態／重大註記／最後編修者 → 增改有效項，並將移除或切離 HAS_ALLERGY 之既有項目全數軟標 status='REMOVED'（記 removed_by/at/reason，嚴禁物理 DELETE）[01_03/D-17][02_01/D-06][01_01/D-12]
   ├─ 🟢 新增｜[UseCase] 擷取 after_snapshot 寫入專屬 patient_allergy_logs（完整前後軌跡，僅限臨床權限可見）[02_01/D-06]
   ├─ 🟣 複用｜[UseCase] 同交易寫入全域 audit_logs（PATIENT_ALLERGY_UPDATED，僅記隱私安全摘要：patientId、chartNo、status 前後值與異動筆數，絕不寫藥物或懷孕明文防行政稽核旁路窺視）[共用: WriteAuditLogUseCase] [01_02/D-03][02_01/D-06]
   └─ 🟢 新增｜[UseCase] 提交交易並回傳 200 最新 PatientAllergyDetailResponseDto（camelCase）[02_01/D-06][01_01/D-06]
```

---

## 3.1 共用元件獨立邏輯樹（供主樹紫色單行引用與 HTML 右側新開 `🟣` 分頁對照）

### [共用: TraceIdMiddleware] 全鏈路請求追蹤（`apps/api/src/medhub_api/common/middleware/trace_id.py`）
```text
├─ ⚪ 沿用｜[Middleware] 取值驗證：解析 X-Request-Id（限 1~64 碼安全字元，不符則生成 req_<16hex>）[01_01/D-03]
├─ ⚪ 沿用｜[Middleware] 寫入 contextvar 與 scope['state'] 並於回應啟動前注入 X-Trace-Id [01_01/D-03][01_01/D-06]
```

### [共用: CsrfHeaderMiddleware] 自訂 CSRF Header 驗證（`apps/api/src/medhub_api/common/middleware/csrf_header.py`）
```text
└─ ⚪ 沿用｜[Middleware] 驗證：非安全 HTTP 方法（POST/PUT/PATCH/DELETE）必帶 X-Requested-With: MedHub，缺漏回 403 CSRF_HEADER_MISSING [01_02/D-04]
```

### [共用: require_permissions] Session 認證與語意化權限守門（`apps/api/src/medhub_api/modules/auth/guards/auth_guards.py`）
```text
├─ ⚪ 沿用｜[Guard] 取值驗證：驗證 HttpOnly medhub_session Cookie 與 Redis Session（失效回 401）[01_02/D-04][01_02/D-06]
├─ ⚪ 沿用｜[Guard] 驗證：核對帳號啟用狀態、Scope 與 Hybrid RBAC（角色聯集＋個人 GRANT/DENY，0 秒生效）[01_03/D-07]
│  └─ 🟢 新增｜[Permissions] 權限目錄擴充至 25 項：新增 ALLERGY_READ（預設醫／護／藥）並將 CLINICAL_BACKGROUND_EDIT／ALLERGY_EDIT 升級為 implemented_in="1.2"（`common/security/permissions.py`）[02_01/D-07]
└─ ⚪ 沿用｜[Guard] 驗證：無任一需求權限（或 PLATFORM 存取 CLINIC 資源）一律拋 403 FORBIDDEN [01_02/D-06]
```

### [共用: ClinicQueryService.get_field_settings] 診所／員工／病人預置欄位規則查詢（`apps/api/src/medhub_api/modules/clinic/services/queries/clinic_query_service.py`）
```text
├─ 🟡 修改｜[Service] 取值：查詢本診所 clinic_field_settings（涵蓋 CLINIC 4 欄、STAFF 6 欄與新增 PATIENT 10 欄）[01_03/D-01][02_01/D-08]
├─ 🟡 修改｜[Service] 缺漏自動補齊預設值（PATIENT 端 phone/address 預設必填，其餘 8 欄預設顯示選填）[02_01/D-08]
└─ 🟡 修改｜[Service] 組裝回傳 ClinicFieldSettingsResponseDto（新增 lockedPatientFields=["name","gender","birthDate"] 與 patientFields）[02_01/D-08]
```

### [共用: LockClinicUseCase] 診所列排他行鎖（`apps/api/src/medhub_api/modules/clinic/use_cases/commands/lock_clinic_use_case.py`）
```text
└─ ⚪ 沿用｜[UseCase] 於現行交易內執行 SELECT clinics FOR UPDATE 鎖定單一診所列，確保高權限政策併發更新序列化 [01_03/D-03][01_03/D-06]
```

### [共用: StaffQueryService.count_active_badged_owners] 有效已綁卡負責人計數（`apps/api/src/medhub_api/modules/staff/services/queries/staff_query_service.py`）
```text
└─ ⚪ 沿用｜[Service] 取值：跨 Boundary 唯讀統計本診所有效且已綁員工卡之 CLINIC_OWNER 人數供 E4 防鎖死判斷 [01_03/D-03][01_03/D-06]
```

### [共用: WriteAuditLogUseCase] 不可竄改安全稽核寫入（`apps/api/src/medhub_api/modules/audit/use_cases/commands/write_audit_log_use_case.py`）
```text
├─ 🟢 新增｜[Enum] AuditEventType 新增 PATIENT_CREATED / PATIENT_UPDATED / PATIENT_CLINICAL_BACKGROUND_UPDATED / PATIENT_ALLERGY_UPDATED（`modules/audit/enums/audit_event_type.py`）[02_01/D-01][02_01/D-06]
└─ ⚪ 沿用｜[UseCase] 於呼叫端同一 UnitOfWork 交易內寫入不可竄改 audit_logs（臨床背景與過敏事件僅收隱私安全摘要，絕不存藥物或懷孕明文）[01_02/D-16][02_01/D-06]
```

---

## 4. Schema 變更樹

### Migration `0004_patient_clinical_policies`（檔名 `apps/api/alembic/versions/0004_patient_clinical_and_clinic_policies.py`，`02_01`，✅ 實作核實版）

```text
Migration 0004_patient_clinical_policies（down_revision = 0003_clinic_settings_staff_rbac）
├─ 🟡 修改｜表 `clinics`：新增 outpatient_workflow_mode（VARCHAR(32) DEFAULT 'STRICT_SEPARATED' + CHECK）與 allow_doctor_edit_vital_signs（BOOLEAN DEFAULT false）[02_01/D-09]
├─ 🟡 修改｜表 `clinic_field_settings`：scope CHECK 擴充納入 PATIENT，並為既有診所冪等補齊 10 列 PATIENT 預設規則（phone/address 預設必填、其餘 8 欄預設選填）[02_01/D-08]
├─ 🟢 新增｜獨立 Boundary `modules/patient/` 四層結構與 `platform` 零臨床 `import-linter` 硬契約（29/29 契約全數 KEPT）[02_01/D-01]
├─ 🟢 新增｜表 `clinic_chart_sequences`（clinic_id PK, next_number BIGINT >= 1, updated_at；單句原子 UPSERT RETURNING 遞增 P000001… 滿百萬自動延伸）[02_01/D-01][02_01/D-03]
├─ 🟢 新增｜表 `patients`（病人終身主檔，嚴禁硬刪，含 updated_at 游標與 external_source 預留）[02_01/D-01][02_01/D-03]
│  ├─ 🟢 新增｜約束 `uq_patients_clinic_chart_no(clinic_id, chart_no)`（第一層終身唯一病歷號）[02_01/D-03]
│  ├─ 🟢 新增｜Partial Unique Index `uq_patients_clinic_document(clinic_id, id_type, id_number) WHERE id_type <> 'NONE' AND id_number IS NOT NULL`（第二層證件硬阻擋 E1）[02_01/D-05]
│  ├─ 🟢 新增｜CHECK 約束：gender 4 值（TW Core）、id_type 6 值（含 ENTRY_PERMIT/OTHER/NONE）、id_type='NONE' 與 id_number 一致性、allergy_status 3 態 [02_01/D-04][02_01/D-06]
│  └─ 🟢 新增｜查詢索引 `ix_patients_clinic_name_birth`、`ix_patients_clinic_phone`、`ix_patients_clinic_updated_at`（加速 E2 防重檔、五條件快查與 FHIR 游標）[02_01/D-05][02_01/D-10][02_01/D-01]
├─ 🟢 新增｜表 `patient_clinical_backgrounds`（1:1 初診健康背景 4 文本欄＋操作者快照＋updated_at 索引）[02_01/D-01]
├─ 🟢 新增｜表 `patient_external_medications`（1:N 他院用藥正規化子表，含 source_type 與非 FK 之 source_clinic_id，嚴守個資隔離）[02_01/D-01][02_01/D-02]
├─ 🟢 新增｜表 `patient_allergies`（1:N 過敏原項目明細，軟解除 status=REMOVED 禁物理硬刪，含 ck_patient_allergies_removed_audit CHECK 與 (clinic_id, patient_id, status) 索引）[02_01/D-01][02_01/D-06]
└─ 🟢 新增｜表 `patient_allergy_logs`（1:N 過敏史與重大臨床註記前後快照留痕表，含 (clinic_id, patient_id, created_at DESC) 索引，僅臨床權限可查）[02_01/D-01][02_01/D-06]
```

---

## 5. 閉環驗證摘要

- **`02_01`**：
  - **內圈工程閉環**：`5/8` 次通過（修正 `ruff` 排序、`pyright strict` 3 處標註、既有整合測試權限數 24→25 與端點修正、前端 3 處 `Button` `variant` 型別）。
    - `make check-contracts`：OpenAPI JSON 與自動生成 TS 型別 0 漂移。
    - `make api-check`：`ruff check` 0 誤、`ruff format --check`（262 檔通過）、`pyright`（strict，0 errors / 0 warnings）、`lint-imports`（**29 kept / 0 broken**，含 `patient` 四層契約與 `platform` 禁依賴 `patient`）、`pytest`（**36/36 passed**）。
    - `make web-check`：`eslint` 0 誤、`prettier --check` 全數通過、`tsc --noEmit` 0 誤、`vitest run`（**10 檔 17/17 passed**）、`vite build` 成功。
  - **真實資料庫整合驗證**：於 `deploy/docker-compose.test.yml`（真實 PostgreSQL 16 ＋ Redis 7）執行 `MEDHUB_TEST_DATABASE_URL=... uv run pytest tests/integration/test_patient_and_clinic_settings_e2e.py` → **3/3 passed**（驗證 Migration `0004`、Partial Unique Index、CHECK 約束與原子配號併發建檔）。
  - **外圈真實瀏覽器全量自測**：`3/5` 輪全數通過（第 1 輪攔截並修正 `AllergyDrawer` 儲存後 `useEffect` 誤重置成功提示與 `playwright.config.ts` `outputDir`；第 2 輪 18/18 條 TC 全過並修正 `PlatformLoginPage` 選擇器；第 3 輪重建乾淨容器後全量 **19/19 passed**，無任何截圖殘留並已執行 `docker compose -f deploy/docker-compose.test.yml down -v` 清理）。
    - `測試案例.md`：`02_01` 歸屬之 **18/18 條 TC（`TC-001`～`TC-016`、`TC-024`、`TC-025`）100% `✅ 通過`**；`⚠️ 特殊備註略過` 0 條；其餘 46 條（`02_02`～`02_04`）標記 `⏭️ 待後續包`。
  - **新增／更新測試清單**：
    - 後端單元：`apps/api/tests/unit/test_patient_validation.py`（新增）、`test_clinic_field_rules.py`、`test_permissions_and_csrf.py`、`test_seed_dev_guardrails.py`
    - 後端整合：`apps/api/tests/integration/test_patient_and_clinic_settings_e2e.py`（新增）、`auth_test_harness.py`、`test_clinic_and_staff_e2e.py`
    - 前端單元：`apps/web/src/features/patients/pages/PatientsPage.test.tsx`（新增）、`apps/web/src/features/clinic/pages/ClinicSettingsPage.test.tsx`、`apps/web/src/features/staff/pages/StaffManagementPage.test.tsx`、`apps/web/src/locales/locales.test.ts`
    - 真實瀏覽器 E2E：`playwright.config.ts`（新增）、`tests/e2e/prd02/02_01_patient_and_settings.spec.ts`（新增，19 項測試完整覆蓋 18 條 `02_01` TC 與前置能力）

