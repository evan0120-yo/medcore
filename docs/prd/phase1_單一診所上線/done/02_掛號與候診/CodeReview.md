# 02：掛號與候診 — Code Review

- **所屬 PRD**：[02_掛號與候診](./02_掛號與候診.md)
- **核實狀態**：`✅ 02_01 ＋ 02_02 實作核實版（已對照固定版本程式碼與真實 PG16／Playwright 實測核實，02_02 停於 feat/02_02 未提交 diff 待使用者掃碼驗收）`
- **已收錄開發任務包**：`02_01`（✅ 實作核實版，已合併並歸檔於 `staging` `dev/done/`）、`02_02`（✅ 實作核實版，全量閉環與真畫面自測通過，待使用者確認合併）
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
- **`02_02`（✅ 實作核實版，18 支 API `13`～`30` 與 Migration `0005` 核實完成）**：
  - **相對設計基準樹有無改動**：**業務邏輯樹零改動（18 支 API 全部 100% 依設計基準樹實作，零漏做、零額外偏離）**；實作細節核實補充：
    - 交錯班別優先序衝突檢查（`_find_overlap_priority_conflicts`）實作驗證採「兩兩直接半開區間交錯比對」（若 A 與 B 本身不交錯、僅同時被第三橋接班 C 交錯，A 與 B 不誤判衝突，而任一時間點 `T` 上同時重疊的所有班別必然兩兩交錯且優先序唯一），與設計基準樹「與交錯對象同值回 409」語意 100% 一致。
  - **開發文件.md 是否於實作期異動**：僅依 `coding-loop` 規範更新頂部 `## 開發與自測追蹤清單` 狀態欄（`⬜ 待開發 → ✅ 已實作待自測 → ✅ 自測通過`），未更動任何業務需求與 API 規格。
  - **決策紀錄.md 是否於實作期異動**：否（0 異動）。
  - **測試案例.md 是否於實作期異動**：僅依 `coding-loop` 規範填入 7 條 `02_02` TC（`TC-026`～`TC-029`、`TC-032`～`TC-034`）之 `✅ 通過` 實測事實與 `02_03` `TC-030`/`TC-031` 骨架完成備註，未改動任何測試步驟或預期結果。
  - **仍為 `⏳ 未審核` 之決策條目清單**：無（本範圍 `02_02/D-01` ～ `02_02/D-10` 共 **10/10 條皆為 `✅ 已審核`**；PRD 02 累計 **21/21 條全數 `✅ 已審核`**）。

---

## 1. 總覽與業務分類清單

累計收錄 PRD `02_掛號與候診` 第 1 包（`02_01`，12 支 API ✅ 實作核實）與第 2 包（`02_02`，18 支 API ✅ 實作核實），共 **30 支 API**。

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

### 診間、班別與門診排班 → 診間維護（`02_02`）
- `13｜GET /api/v1/schedule/rooms`｜查詢本診所診間清單（支援 `includeInactive` 過濾）｜需求依據：`02_02 開發文件 §API #1`｜燈號：`🟢 新增`
- `14｜POST /api/v1/schedule/rooms`｜新增診間（啟用同名 Partial Unique 檢核＋寫稽核）｜需求依據：`02_02 開發文件 §API #2`｜燈號：`🟢 新增`
- `15｜PATCH /api/v1/schedule/rooms/{roomId}`｜編輯／軟停用／重新啟用診間（禁硬刪、不覆寫歷史診次快照）｜需求依據：`02_02 開發文件 §API #3`｜燈號：`🟢 新增`

### 診間、班別與門診排班 → 動態班別時段與交錯派單優先序（`02_02`）
- `16｜GET /api/v1/schedule/shift-templates`｜查詢動態班別（空表首次自動初始化早／午／晚＋半開區間交錯群組運算）｜需求依據：`02_02 開發文件 §API #4`｜燈號：`🟢 新增`
- `17｜POST /api/v1/schedule/shift-templates`｜新增自訂班別（無上限自訂＋時間合法檢核＋交錯優先序自動遞增／防撞）｜需求依據：`02_02 開發文件 §API #5`｜燈號：`🟢 新增`
- `18｜PATCH /api/v1/schedule/shift-templates/{shiftTemplateId}`｜編輯／軟停用／重啟班別（嚴格不更動歷史診次快照 E11）｜需求依據：`02_02 開發文件 §API #6`｜燈號：`🟢 新增`
- `19｜PUT /api/v1/schedule/shift-templates/overlap-priorities`｜批次原子更新交錯班別優先序（一鍵對調零暫存數字操作）｜需求依據：`02_02 開發文件 §API #7`｜燈號：`🟢 新增`

### 診間、班別與門診排班 → 主診人員資格與每週門診範本（`02_02`）
- `20｜GET /api/v1/schedule/practitioners`｜查詢可開診主診人員清單（`ENCOUNTER_WRITE` 能力驅動、對齊 FHIR `Practitioner`）｜需求依據：`02_02 開發文件 §API #8`｜燈號：`🟢 新增`
- `21｜GET /api/v1/schedule/weekly-templates`｜查詢每週固定門診表範本（附 `hasInactiveReference` 停用提示）｜需求依據：`02_02 開發文件 §API #9`｜燈號：`🟢 新增`
- `22｜POST /api/v1/schedule/weekly-templates`｜新增週表規則（停用資源硬阻擋＋同主診跨房軟提示）｜需求依據：`02_02 開發文件 §API #10`｜燈號：`🟢 新增`
- `23｜PATCH /api/v1/schedule/weekly-templates/{templateId}`｜編輯／暫停／啟用週表規則（支援清除名額上限、不動已開診次）｜需求依據：`02_02 開發文件 §API #11`｜燈號：`🟢 新增`
- `24｜DELETE /api/v1/schedule/weekly-templates/{templateId}`｜移除週表範本規則（`ON DELETE SET NULL` 不影響已開診次）｜需求依據：`02_02 開發文件 §API #12`｜燈號：`🟢 新增`
- `25｜POST /api/v1/schedule/weekly-templates/apply`｜一鍵冪等套用週表範本（單次 90 天上限＋排他鎖＋跳過摘要）｜需求依據：`02_02 開發文件 §API #13`｜燈號：`🟢 新增`

### 診間、班別與門診排班 → 門診診次、整診代診與停診骨架（`02_02`）
- `26｜GET /api/v1/schedule/sessions`｜查詢門診診次清單（單次 90 天上限、直接回傳歷史快照欄位）｜需求依據：`02_02 開發文件 §API #14`｜燈號：`🟢 新增`
- `27｜POST /api/v1/schedule/sessions`｜開設單一診次（範本或自訂時段＋PG16 同診間硬擋＋同主診跨房不擋軟提示）｜需求依據：`02_02 開發文件 §API #15`｜燈號：`🟢 新增`
- `28｜PATCH /api/v1/schedule/sessions/{sessionId}`｜編輯 `OPEN` 診次名額上限與備註（非 `OPEN` 回 `409`）｜需求依據：`02_02 開發文件 §API #16`｜燈號：`🟢 新增`
- `29｜POST /api/v1/schedule/sessions/{sessionId}/substitute`｜整診代診更換當班主診人員（寫稽核、預留 `02_03` `TC-030` 連動）｜需求依據：`02_02 開發文件 §API #17`｜燈號：`🟢 新增`
- `30｜POST /api/v1/schedule/sessions/{sessionId}/suspend`｜診次停診轉 `SUSPENDED`（釋放同診間排他鎖、寫稽核、預留 `02_03` `TC-031`）｜需求依據：`02_02 開發文件 §API #18`｜燈號：`🟢 新增`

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

### 13｜GET /api/v1/schedule/rooms — 查詢本診所診間清單（🟢 新增｜✅ `02_02` 實作核實版）
- **操作位置**：管理員開啟 `/schedule` 診間維護頁或開診下拉；櫃檯／醫護藥於掛號與候診頁篩選診間
- **真實入口**：`GET /api/v1/schedule/rooms`（`modules/schedule/controllers/schedule_controller.py` → `list_rooms_use_case.py` → `ScheduleQueryService`）
- **輸入／回傳摘要**：Query `includeInactive`（預設 `true`；下拉帶 `false` 僅取啟用中）→ `200 ClinicRoomListResponseDto`。
- **快取／外部副作用**：唯讀查詢 PostgreSQL，無寫入副作用。

```text
操作位置：/schedule 診間管理頁、開診下拉，或掛號／候診診間清單
├─ 🟣 複用｜[Middleware] 取值：讀取或生成請求 Trace ID 並寫入回應 X-Trace-Id [共用: TraceIdMiddleware] [01_01/D-03]
├─ 🟣 複用｜[Guard] 取值驗證：認證與任一權限守門（CLINIC_SCHEDULE_MANAGE / REGISTRATION_MANAGE / QUEUE_MANAGE / PATIENT_READ，平台回 403）[共用: require_permissions] [01_02/D-06][02_02/D-08]
└─ 🟢 新增｜[Controller] GET /api/v1/schedule/rooms [schedule]（轉交 ListRoomsUseCase）[PRD 02 §4.2]
   ├─ 🟢 新增｜[UseCase] 驗證：UseCase 層防衛性檢查 auth_context.clinic_id 不可為 None（缺漏拋 403 FORBIDDEN）[01_03/D-16]
   └─ 🟢 新增｜[UseCase] 取值：呼叫 ScheduleQueryService.list_rooms(clinic_id, include_inactive) 依 sort_order ASC, created_at ASC 查詢本診所診間並回傳 200 [02_02/D-01][02_02/D-02][01_01/D-06]
```

### 14｜POST /api/v1/schedule/rooms — 新增診間（🟢 新增｜✅ `02_02` 實作核實版）
- **操作位置**：診所管理員／負責人於 `/schedule`「診間維護」分頁新增診間
- **真實入口**：`POST /api/v1/schedule/rooms`（`modules/schedule/controllers/schedule_controller.py` → `create_room_use_case.py` → `ScheduleCommandService` / `WriteAuditLogUseCase`）
- **輸入／回傳摘要**：`CreateRoomRequestDto`（`name`、`roomCode?`、`description?`、`sortOrder?`）→ `201 ClinicRoomDto`（同名回 `409 SCHEDULE_ROOM_NAME_DUPLICATE`）。
- **快取／外部副作用**：寫入 `clinic_rooms`，同交易寫入 `SCHEDULE_ROOM_CREATED` 安全稽核。

```text
操作位置：管理員／負責人於 /schedule 診間維護分頁送出新增診間
├─ 🟣 複用｜[Middleware] 取值：讀取或生成請求 Trace ID 並寫入回應 X-Trace-Id [共用: TraceIdMiddleware] [01_01/D-03]
├─ 🟣 複用｜[Middleware] 驗證：CSRF 自訂 Header（X-Requested-With: MedHub，缺漏回 403）[共用: CsrfHeaderMiddleware] [01_02/D-04]
├─ 🟣 複用｜[Guard] 取值驗證：認證與權限守門（CLINIC_SCHEDULE_MANAGE；非排班角色與平台回 403）[共用: require_permissions] [01_02/D-06][02_02/D-08]
└─ 🟢 新增｜[Controller] POST /api/v1/schedule/rooms [schedule]（轉交 CreateRoomUseCase）[PRD 02 §4.2]
   ├─ 🟢 新增｜[UseCase] 驗證：UseCase 層防衛性檢查 auth_context.clinic_id 不可為 None（缺漏拋 403 FORBIDDEN）[01_03/D-16]
   ├─ 🟢 新增｜[UseCase] 開啟單一 UnitOfWork 交易，呼叫 ScheduleCommandService.create_room [01_01/D-12][02_02/D-01][02_02/D-02]
   │  ├─ 🟢 新增｜[Service] 驗證：去空白正規化後檢核啟用中診間同名不重複（預檢＋DB Partial Unique Index 兜底回 409 SCHEDULE_ROOM_NAME_DUPLICATE）[02_02/D-02]
   │  └─ 🟢 新增｜[Service] 寫入 clinic_rooms（預設 is_active=True）並組裝稽核 after_data 與 DTO [02_02/D-02]
   ├─ 🟣 複用｜[UseCase] 同交易寫入 SCHEDULE_ROOM_CREATED 安全稽核（一般營運事件，負責人與管理員皆可查）[共用: WriteAuditLogUseCase] [01_02/D-16][02_02/D-08]
   └─ 🟢 新增｜[UseCase] 提交交易並回傳 201 ClinicRoomDto（camelCase）[01_01/D-06]
```

### 15｜PATCH /api/v1/schedule/rooms/{roomId} — 編輯／軟停用／重新啟用診間（🟢 新增｜✅ `02_02` 實作核實版）
- **操作位置**：診所管理員／負責人於 `/schedule` 編輯診間名稱／說明／排序或切換啟用狀態（全系統嚴禁 `DELETE /rooms`）
- **真實入口**：`PATCH /api/v1/schedule/rooms/{roomId}`（`modules/schedule/controllers/schedule_controller.py` → `update_room_use_case.py` → `ScheduleCommandService` / `WriteAuditLogUseCase`）
- **輸入／回傳摘要**：`UpdateRoomRequestDto`（選填 `name`、`roomCode`、`description`、`sortOrder`、`isActive`）→ `200 ClinicRoomDto`。
- **快取／外部副作用**：更新 `clinic_rooms`（絕不覆寫歷史 `clinic_sessions.room_name_snapshot`），同交易寫入 `SCHEDULE_ROOM_UPDATED` 安全稽核。

```text
操作位置：管理員／負責人於 /schedule 診間維護分頁編輯或切換診間啟用狀態
├─ 🟣 複用｜[Middleware] 取值：讀取或生成請求 Trace ID 並寫入回應 X-Trace-Id [共用: TraceIdMiddleware] [01_01/D-03]
├─ 🟣 複用｜[Middleware] 驗證：CSRF 自訂 Header（X-Requested-With: MedHub，缺漏回 403）[共用: CsrfHeaderMiddleware] [01_02/D-04]
├─ 🟣 複用｜[Guard] 取值驗證：認證與權限守門（CLINIC_SCHEDULE_MANAGE）[共用: require_permissions] [01_02/D-06][02_02/D-08]
└─ 🟢 新增｜[Controller] PATCH /api/v1/schedule/rooms/{roomId} [schedule]（轉交 UpdateRoomUseCase）[PRD 02 §4.2]
   ├─ 🟢 新增｜[UseCase] 驗證：UseCase 層防衛性檢查 auth_context.clinic_id 不可為 None（缺漏拋 403 FORBIDDEN）[01_03/D-16]
   ├─ 🟢 新增｜[UseCase] 開啟單一 UnitOfWork 交易，呼叫 ScheduleCommandService.update_room [01_01/D-12][02_02/D-02]
   │  ├─ 🟢 新增｜[Service] 取值驗證：鎖定查詢本診所目標診間（不存在回 404），留存稽核 before_data [02_02/D-02][01_01/D-06]
   │  ├─ 🟢 新增｜[Service] 驗證：若更新後為啟用狀態，檢核名稱未與同診所他房（id != roomId）衝突（409 SCHEDULE_ROOM_NAME_DUPLICATE）[02_02/D-02]
   │  └─ 🟢 新增｜[Service] 更新 clinic_rooms（絕不修改歷史 clinic_sessions.room_name_snapshot），組裝 after_data 與 DTO [02_02/D-02]
   ├─ 🟣 複用｜[UseCase] 同交易寫入 SCHEDULE_ROOM_UPDATED 安全稽核（含前後值與啟用切換）[共用: WriteAuditLogUseCase] [01_02/D-16][02_02/D-08]
   └─ 🟢 新增｜[UseCase] 提交交易並回傳 200 ClinicRoomDto（camelCase）[01_01/D-06]
```

### 16｜GET /api/v1/schedule/shift-templates — 查詢動態班別與交錯群組（🟢 新增｜✅ `02_02` 實作核實版）
- **操作位置**：管理員開啟 `/schedule`「動態班別時段」分頁或開診／週表班別下拉；櫃檯／醫護藥於掛號與候診頁參考班別
- **真實入口**：`GET /api/v1/schedule/shift-templates`（`modules/schedule/controllers/schedule_controller.py` → `list_shift_templates_use_case.py` → `ScheduleQueryService` / `ScheduleCommandService`）
- **輸入／回傳摘要**：Query `includeInactive`（預設 `true`；前端列表預設僅顯示啟用中並附「顯示已停用」切換開關）→ `200 ShiftTemplateListResponseDto`（含 `items`、`hasOverlaps`、`overlapGroups`）。
- **快取／外部副作用**：平時唯讀查詢；僅在全新診所全表筆數為 0（含已停用）時，於排他鎖下自動冪等補建預設早／午／晚三段範本。

```text
操作位置：/schedule 動態班別時段分頁、開診下拉，或掛號／候診班別清單
├─ 🟣 複用｜[Middleware] 取值：讀取或生成請求 Trace ID 並寫入回應 X-Trace-Id [共用: TraceIdMiddleware] [01_01/D-03]
├─ 🟣 複用｜[Guard] 取值驗證：認證與任一權限守門（CLINIC_SCHEDULE_MANAGE / REGISTRATION_MANAGE / QUEUE_MANAGE / PATIENT_READ，平台回 403）[共用: require_permissions] [01_02/D-06][02_02/D-08]
└─ 🟢 新增｜[Controller] GET /api/v1/schedule/shift-templates [schedule]（轉交 ListShiftTemplatesUseCase）[PRD 02 §4.2]
   ├─ 🟢 新增｜[UseCase] 驗證：UseCase 層防衛性檢查 auth_context.clinic_id 不可為 None（缺漏拋 403 FORBIDDEN）[01_03/D-16]
   ├─ 🟢 新增｜[UseCase] 取值驗證：查本診所是否尚無任何班別（全表筆數含已停用 == 0）；若為空則於單一交易＋診所排他鎖下冪等補建早／午／晚三段預設範本 [共用: LockClinicUseCase] [01_03/D-03][02_02/D-03]
   └─ 🟢 新增｜[UseCase] 取值：呼叫 ScheduleQueryService.list_shift_templates 依 start_time ASC, sort_order ASC 查詢班別，並以半開區間 [start, end) 運算 hasOverlaps 與 overlapGroups 回傳 200 [02_02/D-03][01_01/D-06]
```

### 17｜POST /api/v1/schedule/shift-templates — 新增自訂班別（🟢 新增｜✅ `02_02` 實作核實版）
- **操作位置**：診所管理員／負責人於 `/schedule`「動態班別時段」分頁新增任意自訂班別
- **真實入口**：`POST /api/v1/schedule/shift-templates`（`modules/schedule/controllers/schedule_controller.py` → `create_shift_template_use_case.py` → `ScheduleCommandService` / `WriteAuditLogUseCase`）
- **輸入／回傳摘要**：`CreateShiftTemplateRequestDto`（`name`、`startTime`、`endTime`、`overlapPriority?`、`sortOrder?`）→ `201 ShiftTemplateMutationResponseDto`。
- **快取／外部副作用**：於診所排他鎖下寫入 `shift_templates`，同交易寫入 `SCHEDULE_SHIFT_TEMPLATE_CREATED` 安全稽核。

```text
操作位置：管理員／負責人於 /schedule 動態班別分頁送出新增自訂班別
├─ 🟣 複用｜[Middleware] 取值：讀取或生成請求 Trace ID 並寫入回應 X-Trace-Id [共用: TraceIdMiddleware] [01_01/D-03]
├─ 🟣 複用｜[Middleware] 驗證：CSRF 自訂 Header（X-Requested-With: MedHub，缺漏回 403）[共用: CsrfHeaderMiddleware] [01_02/D-04]
├─ 🟣 複用｜[Guard] 取值驗證：認證與權限守門（CLINIC_SCHEDULE_MANAGE）[共用: require_permissions] [01_02/D-06][02_02/D-08]
└─ 🟢 新增｜[Controller] POST /api/v1/schedule/shift-templates [schedule]（轉交 CreateShiftTemplateUseCase）[PRD 02 §4.2]
   ├─ 🟢 新增｜[UseCase] 驗證：UseCase 層防衛性檢查 auth_context.clinic_id 不可為 None（缺漏拋 403 FORBIDDEN）[01_03/D-16]
   ├─ 🟢 新增｜[UseCase] 驗證：檢核當日時間區間 end_time > start_time（不符回 400 SCHEDULE_INVALID_TIME_RANGE）[02_02/D-09]
   ├─ 🟢 新增｜[UseCase] 開啟單一 UnitOfWork 交易，先執行診所排他鎖序列化班別交錯與同名檢查 [共用: LockClinicUseCase] [01_01/D-12][01_03/D-03][02_02/D-03]
   ├─ 🟢 新增｜[UseCase] 呼叫 ScheduleCommandService.create_shift_template [02_02/D-03]
   │  ├─ 🟢 新增｜[Service] 驗證：正規化去空白後檢核同診所啟用中班別名稱不重複（409 SCHEDULE_SHIFT_NAME_DUPLICATE）[02_02/D-02][02_02/D-03]
   │  ├─ 🟢 新增｜[Service] 取值驗證：找出所有半開區間交錯之啟用班別；未指定 overlapPriority 時自動指派 max+1（預設後班較高），已指定卻與交錯對象同值回 409 SCHEDULE_SHIFT_OVERLAP_PRIORITY_CONFLICT [02_02/D-03]
   │  └─ 🟢 新增｜[Service] 寫入 shift_templates（code=NULL, is_active=True）並重算最新 overlapGroups 與 after_data [02_02/D-03]
   ├─ 🟣 複用｜[UseCase] 同交易寫入 SCHEDULE_SHIFT_TEMPLATE_CREATED 安全稽核 [共用: WriteAuditLogUseCase] [01_02/D-16][02_02/D-08]
   └─ 🟢 新增｜[UseCase] 提交交易並回傳 201 ShiftTemplateMutationResponseDto（camelCase）[01_01/D-06]
```

### 18｜PATCH /api/v1/schedule/shift-templates/{shiftTemplateId} — 編輯／軟停用／重啟班別（🟢 新增｜✅ `02_02` 實作核實版）
- **操作位置**：診所管理員／負責人於 `/schedule` 修改班別名稱、時間、交錯優先序或軟停用／重啟（嚴禁硬刪除）
- **真實入口**：`PATCH /api/v1/schedule/shift-templates/{shiftTemplateId}`（`modules/schedule/controllers/schedule_controller.py` → `update_shift_template_use_case.py` → `ScheduleCommandService` / `WriteAuditLogUseCase`）
- **輸入／回傳摘要**：`UpdateShiftTemplateRequestDto`（選填 `name`、`startTime`、`endTime`、`overlapPriority`、`sortOrder`、`isActive`）→ `200 ShiftTemplateMutationResponseDto`。
- **快取／外部副作用**：僅更新 `shift_templates`（嚴禁改寫歷史 `clinic_sessions` 時間與名稱快照 E11），同交易寫入 `SCHEDULE_SHIFT_TEMPLATE_UPDATED` 安全稽核。

```text
操作位置：管理員／負責人於 /schedule 動態班別分頁編輯或停用班別模板
├─ 🟣 複用｜[Middleware] 取值：讀取或生成請求 Trace ID 並寫入回應 X-Trace-Id [共用: TraceIdMiddleware] [01_01/D-03]
├─ 🟣 複用｜[Middleware] 驗證：CSRF 自訂 Header（X-Requested-With: MedHub，缺漏回 403）[共用: CsrfHeaderMiddleware] [01_02/D-04]
├─ 🟣 複用｜[Guard] 取值驗證：認證與權限守門（CLINIC_SCHEDULE_MANAGE）[共用: require_permissions] [01_02/D-06][02_02/D-08]
└─ 🟢 新增｜[Controller] PATCH /api/v1/schedule/shift-templates/{shiftTemplateId} [schedule]（轉交 UpdateShiftTemplateUseCase）[PRD 02 §4.2]
   ├─ 🟢 新增｜[UseCase] 驗證：UseCase 層防衛性檢查 auth_context.clinic_id 不可為 None（缺漏拋 403 FORBIDDEN）[01_03/D-16]
   ├─ 🟢 新增｜[UseCase] 開啟單一 UnitOfWork 交易，先執行診所排他鎖 [共用: LockClinicUseCase] [01_01/D-12][01_03/D-03][02_02/D-03]
   ├─ 🟢 新增｜[UseCase] 呼叫 ScheduleCommandService.update_shift_template [02_02/D-02][02_02/D-03][02_02/D-09]
   │  ├─ 🟢 新增｜[Service] 取值驗證：鎖定查詢目標班別（不存在回 404），留存 before_data，合併檢核 end_time > start_time（400 SCHEDULE_INVALID_TIME_RANGE）[02_02/D-09][01_01/D-06]
   │  ├─ 🟢 新增｜[Service] 驗證：若更新後為啟用狀態，檢核同名不撞他班（409）且交錯對象之 overlap_priority 不重複（409 SCHEDULE_SHIFT_OVERLAP_PRIORITY_CONFLICT）[02_02/D-02][02_02/D-03]
   │  └─ 🟢 新增｜[Service] 僅更新 shift_templates（嚴禁修改任何既有 clinic_sessions 歷史時間與名稱快照），重算 overlapGroups 與 after_data [02_02/D-02][02_02/D-03]
   ├─ 🟣 複用｜[UseCase] 同交易寫入 SCHEDULE_SHIFT_TEMPLATE_UPDATED 安全稽核 [共用: WriteAuditLogUseCase] [01_02/D-16][02_02/D-08]
   └─ 🟢 新增｜[UseCase] 提交交易並回傳 200 ShiftTemplateMutationResponseDto（camelCase）[01_01/D-06]
```

### 19｜PUT /api/v1/schedule/shift-templates/overlap-priorities — 批次原子更新交錯優先序（🟢 新增｜✅ `02_02` 實作核實版）
- **操作位置**：診所管理員／負責人於 `/schedule` 交錯班別優先序區一鍵對調或批次儲存排序
- **真實入口**：`PUT /api/v1/schedule/shift-templates/overlap-priorities`（`modules/schedule/controllers/schedule_controller.py` → `update_shift_overlap_priorities_use_case.py` → `ScheduleCommandService` / `WriteAuditLogUseCase`）
- **輸入／回傳摘要**：`UpdateShiftOverlapPrioritiesRequestDto`（`items: [{ shiftTemplateId, overlapPriority }]`）→ `200 ShiftTemplateListResponseDto`。
- **快取／外部副作用**：於診所排他鎖下整批更新 `shift_templates.overlap_priority`，同交易寫入 `SCHEDULE_SHIFT_TEMPLATE_UPDATED` 安全稽核。

```text
操作位置：管理員／負責人於 /schedule 班別交錯優先序區一鍵儲存排序
├─ 🟣 複用｜[Middleware] 取值：讀取或生成請求 Trace ID 並寫入回應 X-Trace-Id [共用: TraceIdMiddleware] [01_01/D-03]
├─ 🟣 複用｜[Middleware] 驗證：CSRF 自訂 Header（X-Requested-With: MedHub，缺漏回 403）[共用: CsrfHeaderMiddleware] [01_02/D-04]
├─ 🟣 複用｜[Guard] 取值驗證：認證與權限守門（CLINIC_SCHEDULE_MANAGE）[共用: require_permissions] [01_02/D-06][02_02/D-08]
└─ 🟢 新增｜[Controller] PUT /api/v1/schedule/shift-templates/overlap-priorities [schedule]（轉交 UpdateShiftOverlapPrioritiesUseCase）[PRD 02 §4.2]
   ├─ 🟢 新增｜[UseCase] 驗證：UseCase 層防衛性檢查 auth_context.clinic_id 不可為 None（缺漏拋 403 FORBIDDEN）[01_03/D-16]
   ├─ 🟢 新增｜[UseCase] 開啟單一 UnitOfWork 交易，先執行診所排他鎖 [共用: LockClinicUseCase] [01_01/D-12][01_03/D-03][02_02/D-03]
   ├─ 🟢 新增｜[UseCase] 呼叫 ScheduleCommandService.update_overlap_priorities [02_02/D-03]
   │  ├─ 🟢 新增｜[Service] 取值驗證：檢核清單所有 shiftTemplateId 皆屬本診所（缺漏回 404）且 overlapPriority >= 1（400）[02_02/D-03][01_01/D-06]
   │  ├─ 🟢 新增｜[Service] 驗證：以套用後之最終全量優先序檢核所有啟用交錯配對，若任一交錯組內存在同值回 409 SCHEDULE_SHIFT_OVERLAP_PRIORITY_CONFLICT [02_02/D-03]
   │  └─ 🟢 新增｜[Service] 整批更新 shift_templates.overlap_priority，組裝前後快照與最新 overlapGroups [02_02/D-03]
   ├─ 🟣 複用｜[UseCase] 同交易寫入 SCHEDULE_SHIFT_TEMPLATE_UPDATED 安全稽核 [共用: WriteAuditLogUseCase] [01_02/D-16][02_02/D-08]
   └─ 🟢 新增｜[UseCase] 提交交易並回傳 200 ShiftTemplateListResponseDto（camelCase）[01_01/D-06]
```

### 20｜GET /api/v1/schedule/practitioners — 查詢本診所可開診主診人員清單（🟢 新增｜✅ `02_02` 實作核實版）
- **操作位置**：管理員開啟 `/schedule` 開診次／整診代診／新增週表規則時載入主診人員下拉選單
- **真實入口**：`GET /api/v1/schedule/practitioners`（`modules/schedule/controllers/schedule_controller.py` → `list_practitioners_use_case.py` → `StaffQueryService`）
- **輸入／回傳摘要**：無參數 → `200 SchedulablePractitionerListResponseDto`（`id`、`displayName`、`primaryRole`、`roles`、`jobTitle`）。
- **快取／外部副作用**：唯讀跨 Boundary 查詢 `StaffQueryService`，無寫入副作用。

```text
操作位置：管理員於 /schedule 開診、整診代診或建立週表範本時選擇主診人員
├─ 🟣 複用｜[Middleware] 取值：讀取或生成請求 Trace ID 並寫入回應 X-Trace-Id [共用: TraceIdMiddleware] [01_01/D-03]
├─ 🟣 複用｜[Guard] 取值驗證：認證與任一權限守門（CLINIC_SCHEDULE_MANAGE / REGISTRATION_MANAGE，平台回 403）[共用: require_permissions] [01_02/D-06][02_02/D-08]
└─ 🟢 新增｜[Controller] GET /api/v1/schedule/practitioners [schedule]（轉交 ListPractitionersUseCase）[PRD 02 §4.2]
   ├─ 🟢 新增｜[UseCase] 驗證：UseCase 層防衛性檢查 auth_context.clinic_id 不可為 None（缺漏拋 403 FORBIDDEN）[01_03/D-16]
   └─ 🟢 新增｜[UseCase] 取值：跨 Boundary 呼叫 StaffQueryService.list_schedulable_practitioners(clinic_id) 篩選「啟用中且有效 Hybrid RBAC 權限含 ENCOUNTER_WRITE」之員工並回傳 200 [共用: StaffQueryService.list_schedulable_practitioners] [02_02/D-04][01_03/D-07][01_01/D-06]
```

### 21｜GET /api/v1/schedule/weekly-templates — 查詢每週固定門診表範本（🟢 新增｜✅ `02_02` 實作核實版）
- **操作位置**：管理員／負責人開啟 `/schedule`「每週固定範本」分頁
- **真實入口**：`GET /api/v1/schedule/weekly-templates`（`modules/schedule/controllers/schedule_controller.py` → `list_weekly_templates_use_case.py` → `ScheduleQueryService`）
- **輸入／回傳摘要**：無參數 → `200 WeeklyScheduleTemplateListResponseDto`（含關聯啟用現況與 `hasInactiveReference`）。
- **快取／外部副作用**：唯讀查詢 PostgreSQL，無寫入副作用。

```text
操作位置：管理員／負責人開啟 /schedule 每週固定範本分頁
├─ 🟣 複用｜[Middleware] 取值：讀取或生成請求 Trace ID 並寫入回應 X-Trace-Id [共用: TraceIdMiddleware] [01_01/D-03]
├─ 🟣 複用｜[Guard] 取值驗證：認證與權限守門（CLINIC_SCHEDULE_MANAGE）[共用: require_permissions] [01_02/D-06][02_02/D-08]
└─ 🟢 新增｜[Controller] GET /api/v1/schedule/weekly-templates [schedule]（轉交 ListWeeklyTemplatesUseCase）[PRD 02 §4.2]
   ├─ 🟢 新增｜[UseCase] 驗證：UseCase 層防衛性檢查 auth_context.clinic_id 不可為 None（缺漏拋 403 FORBIDDEN）[01_03/D-16]
   └─ 🟢 新增｜[UseCase] 取值：查詢本診所週表範本並組裝關聯診間／班別／主診人員現況與 hasInactiveReference 警示旗標，回傳 200 [02_02/D-06][02_02/D-10][01_01/D-06]
```

### 22｜POST /api/v1/schedule/weekly-templates — 新增每週固定範本規則（🟢 新增｜✅ `02_02` 實作核實版）
- **操作位置**：管理員／負責人於 `/schedule` 新增一條固定門診表規則
- **真實入口**：`POST /api/v1/schedule/weekly-templates`（`modules/schedule/controllers/schedule_controller.py` → `create_weekly_template_use_case.py` → `ScheduleCommandService` / `WriteAuditLogUseCase`）
- **輸入／回傳摘要**：`CreateWeeklyTemplateRequestDto` → `201 WeeklyScheduleTemplateMutationResponseDto`（含 `practitionerOverlapWarnings`）。
- **快取／外部副作用**：寫入 `weekly_schedule_templates`，同交易寫入 `SCHEDULE_WEEKLY_TEMPLATE_CREATED` 安全稽核。

```text
操作位置：管理員／負責人於 /schedule 每週固定範本分頁新增排班規則
├─ 🟣 複用｜[Middleware] 取值：讀取或生成請求 Trace ID 並寫入回應 X-Trace-Id [共用: TraceIdMiddleware] [01_01/D-03]
├─ 🟣 複用｜[Middleware] 驗證：CSRF 自訂 Header（X-Requested-With: MedHub，缺漏回 403）[共用: CsrfHeaderMiddleware] [01_02/D-04]
├─ 🟣 複用｜[Guard] 取值驗證：認證與權限守門（CLINIC_SCHEDULE_MANAGE）[共用: require_permissions] [01_02/D-06][02_02/D-08]
└─ 🟢 新增｜[Controller] POST /api/v1/schedule/weekly-templates [schedule]（轉交 CreateWeeklyTemplateUseCase）[PRD 02 §4.2]
   ├─ 🟢 新增｜[UseCase] 驗證：UseCase 層防衛性檢查 auth_context.clinic_id 不可為 None（缺漏拋 403 FORBIDDEN）[01_03/D-16]
   ├─ 🟢 新增｜[UseCase] 開啟單一 UnitOfWork 交易，呼叫 ScheduleCommandService.create_weekly_template [01_01/D-12][02_02/D-06]
   │  ├─ 🟢 新增｜[Service] 取值驗證：查驗目標診間與班別皆屬本診所且啟用中（不存在 404；已停用回 400 SCHEDULE_ROOM_INACTIVE / SCHEDULE_SHIFT_INACTIVE）[02_02/D-10]
   │  ├─ 🟣 複用｜[Service] 取值驗證：檢核目標主診人員啟用且具 ENCOUNTER_WRITE（否則 400 SCHEDULE_PRACTITIONER_NOT_ELIGIBLE）[共用: StaffQueryService.list_schedulable_practitioners] [02_02/D-04]
   │  ├─ 🟢 新增｜[Service] 驗證：檢核啟用中同 (day_of_week, shift_template_id, room_id) 不重複（409 SCHEDULE_WEEKLY_TEMPLATE_DUPLICATE）[02_02/D-06]
   │  ├─ 🟢 新增｜[Service] 取值：查詢同星期重疊時段該主診人員於他房之啟用週表規則，組裝 practitionerOverlapWarnings（絕不阻擋）[02_02/D-05]
   │  └─ 🟢 新增｜[Service] 寫入 weekly_schedule_templates 並組裝 after_data 與 DTO [02_02/D-06]
   ├─ 🟣 複用｜[UseCase] 同交易寫入 SCHEDULE_WEEKLY_TEMPLATE_CREATED 安全稽核 [共用: WriteAuditLogUseCase] [01_02/D-16][02_02/D-08]
   └─ 🟢 新增｜[UseCase] 提交交易並回傳 201（含 practitionerOverlapWarnings，camelCase）[01_01/D-06]
```

### 23｜PATCH /api/v1/schedule/weekly-templates/{templateId} — 編輯／暫停／啟用週表規則（🟢 新增｜✅ `02_02` 實作核實版）
- **操作位置**：管理員／負責人於 `/schedule` 編輯週表規則（換主診、改名額上限、切換 `isActive`）
- **真實入口**：`PATCH /api/v1/schedule/weekly-templates/{templateId}`（`modules/schedule/controllers/schedule_controller.py` → `update_weekly_template_use_case.py` → `ScheduleCommandService` / `WriteAuditLogUseCase`）
- **輸入／回傳摘要**：`UpdateWeeklyTemplateRequestDto` → `200 WeeklyScheduleTemplateMutationResponseDto`。
- **快取／外部副作用**：更新 `weekly_schedule_templates`（不動已開診次），同交易寫入 `SCHEDULE_WEEKLY_TEMPLATE_UPDATED` 安全稽核。

```text
操作位置：管理員／負責人於 /schedule 每週固定範本分頁編輯規則
├─ 🟣 複用｜[Middleware] 取值：讀取或生成請求 Trace ID 並寫入回應 X-Trace-Id [共用: TraceIdMiddleware] [01_01/D-03]
├─ 🟣 複用｜[Middleware] 驗證：CSRF 自訂 Header（X-Requested-With: MedHub，缺漏回 403）[共用: CsrfHeaderMiddleware] [01_02/D-04]
├─ 🟣 複用｜[Guard] 取值驗證：認證與權限守門（CLINIC_SCHEDULE_MANAGE）[共用: require_permissions] [01_02/D-06][02_02/D-08]
└─ 🟢 新增｜[Controller] PATCH /api/v1/schedule/weekly-templates/{templateId} [schedule]（轉交 UpdateWeeklyTemplateUseCase）[PRD 02 §4.2]
   ├─ 🟢 新增｜[UseCase] 驗證：UseCase 層防衛性檢查 auth_context.clinic_id 不可為 None（缺漏拋 403 FORBIDDEN）[01_03/D-16]
   ├─ 🟢 新增｜[UseCase] 開啟單一 UnitOfWork 交易，呼叫 ScheduleCommandService.update_weekly_template [01_01/D-12][02_02/D-06]
   │  ├─ 🟢 新增｜[Service] 取值驗證：鎖定查本診所目標規則（404）並留 before_data；更新後若啟用，重驗診間／班別啟用中、主診人員具 ENCOUNTER_WRITE 且排除自身不撞同 (day, shift, room)（400 / 409）[02_02/D-04][02_02/D-06][02_02/D-10]
   │  └─ 🟢 新增｜[Service] 更新 weekly_schedule_templates（支援 model_fields_set 傳 null 清除名額上限，不動已開診次），組裝 practitionerOverlapWarnings 與 after_data [02_02/D-05][02_02/D-06]
   ├─ 🟣 複用｜[UseCase] 同交易寫入 SCHEDULE_WEEKLY_TEMPLATE_UPDATED 安全稽核 [共用: WriteAuditLogUseCase] [01_02/D-16][02_02/D-08]
   └─ 🟢 新增｜[UseCase] 提交交易並回傳 200（camelCase）[01_01/D-06]
```

### 24｜DELETE /api/v1/schedule/weekly-templates/{templateId} — 移除週表範本規則（🟢 新增｜✅ `02_02` 實作核實版）
- **操作位置**：管理員／負責人於 `/schedule` 刪除不再需要之週表範本規則
- **真實入口**：`DELETE /api/v1/schedule/weekly-templates/{templateId}`（`modules/schedule/controllers/schedule_controller.py` → `delete_weekly_template_use_case.py` → `ScheduleCommandService` / `WriteAuditLogUseCase`）
- **輸入／回傳摘要**：無請求 Body → `204 No Content`。
- **快取／外部副作用**：刪除 `weekly_schedule_templates` 列（`clinic_sessions.source_weekly_template_id` 自動走 `ON DELETE SET NULL`，絕不影響已開診次），同交易寫入 `SCHEDULE_WEEKLY_TEMPLATE_DELETED` 安全稽核。

```text
操作位置：管理員／負責人於 /schedule 每週固定範本分頁刪除一條排班規則
├─ 🟣 複用｜[Middleware] 取值：讀取或生成請求 Trace ID 並寫入回應 X-Trace-Id [共用: TraceIdMiddleware] [01_01/D-03]
├─ 🟣 複用｜[Middleware] 驗證：CSRF 自訂 Header（X-Requested-With: MedHub，缺漏回 403）[共用: CsrfHeaderMiddleware] [01_02/D-04]
├─ 🟣 複用｜[Guard] 取值驗證：認證與權限守門（CLINIC_SCHEDULE_MANAGE）[共用: require_permissions] [01_02/D-06][02_02/D-08]
└─ 🟢 新增｜[Controller] DELETE /api/v1/schedule/weekly-templates/{templateId} [schedule]（轉交 DeleteWeeklyTemplateUseCase）[PRD 02 §4.2]
   ├─ 🟢 新增｜[UseCase] 驗證：UseCase 層防衛性檢查 auth_context.clinic_id 不可為 None（缺漏拋 403 FORBIDDEN）[01_03/D-16]
   ├─ 🟢 新增｜[UseCase] 開啟單一 UnitOfWork 交易：查本診所目標規則（404）留 before_data 後刪除（clinic_sessions.source_weekly_template_id 走 ON DELETE SET NULL）[01_01/D-12][02_02/D-06]
   ├─ 🟣 複用｜[UseCase] 同交易寫入 SCHEDULE_WEEKLY_TEMPLATE_DELETED 安全稽核 [共用: WriteAuditLogUseCase] [01_02/D-16][02_02/D-08]
   └─ 🟢 新增｜[UseCase] 提交交易並回傳 204 No Content [01_01/D-06]
```

### 25｜POST /api/v1/schedule/weekly-templates/apply — 一鍵冪等套用週表範本（🟢 新增｜✅ `02_02` 實作核實版）
- **操作位置**：管理員／負責人於 `/schedule` 點擊「一鍵套用產生診次」至指定日期區間
- **真實入口**：`POST /api/v1/schedule/weekly-templates/apply`（`modules/schedule/controllers/schedule_controller.py` → `apply_weekly_templates_use_case.py` → `ScheduleCommandService` / `WriteAuditLogUseCase`）
- **輸入／回傳摘要**：`ApplyWeeklyTemplatesRequestDto`（`startDate`、`endDate`）→ `200 ApplyWeeklyTemplatesResponseDto`（含建立與跳過摘要及軟提示）。
- **快取／外部副作用**：於診所排他鎖下批量新增 `clinic_sessions`（冪等跳過重疊與停用），同交易寫入 `SCHEDULE_WEEKLY_TEMPLATE_APPLIED` 安全稽核。

```text
操作位置：管理員／負責人於 /schedule 點擊一鍵套用週表範本至指定日期區間
├─ 🟣 複用｜[Middleware] 取值：讀取或生成請求 Trace ID 並寫入回應 X-Trace-Id [共用: TraceIdMiddleware] [01_01/D-03]
├─ 🟣 複用｜[Middleware] 驗證：CSRF 自訂 Header（X-Requested-With: MedHub，缺漏回 403）[共用: CsrfHeaderMiddleware] [01_02/D-04]
├─ 🟣 複用｜[Guard] 取值驗證：認證與權限守門（CLINIC_SCHEDULE_MANAGE）[共用: require_permissions] [01_02/D-06][02_02/D-08]
└─ 🟢 新增｜[Controller] POST /api/v1/schedule/weekly-templates/apply [schedule]（轉交 ApplyWeeklyTemplatesUseCase）[PRD 02 §4.2]
   ├─ 🟢 新增｜[UseCase] 驗證：UseCase 層防衛性檢查 auth_context.clinic_id 不可為 None（缺漏拋 403 FORBIDDEN）[01_03/D-16]
   ├─ 🟢 新增｜[UseCase] 驗證：檢核 endDate >= startDate 且跨距 <= 90 天（否則回 400 SCHEDULE_DATE_RANGE_INVALID）[02_02/D-06][02_02/D-10]
   ├─ 🟢 新增｜[UseCase] 開啟單一 UnitOfWork 交易，先執行診所排他鎖防併發重複套用 [共用: LockClinicUseCase] [01_01/D-12][01_03/D-03][02_02/D-06]
   ├─ 🟢 新增｜[UseCase] 呼叫 ScheduleCommandService.apply_weekly_templates [02_02/D-06]
   │  ├─ 🟢 新增｜[Service] 取值：載入本診所所有啟用中週表規則、關聯診間／班別、可開診主診人員映射表，與區間內既有非停診診次 [02_02/D-04][02_02/D-06]
   │  └─ 🟢 新增｜[Service] 逐日套用：診間／班別／主診停用或失格者跳過（skippedInactiveCount）；同診間已存在非停診重疊診次者安全冪等跳過（skippedOverlapCount）；其餘以 Asia/Taipei 衍生 starts_at/ends_at 與全欄位快照批量寫入 clinic_sessions，並蒐集同主診跨診間軟提示 [02_02/D-02][02_02/D-05][02_02/D-06][02_02/D-09]
   ├─ 🟣 複用｜[UseCase] 同交易寫入 SCHEDULE_WEEKLY_TEMPLATE_APPLIED 安全稽核（含建立數與跳過數摘要）[共用: WriteAuditLogUseCase] [01_02/D-16][02_02/D-08]
   └─ 🟢 新增｜[UseCase] 提交交易並回傳 200 ApplyWeeklyTemplatesResponseDto（camelCase）[01_01/D-06]
```

### 26｜GET /api/v1/schedule/sessions — 查詢門診診次清單（🟢 新增｜✅ `02_02` 實作核實版）
- **操作位置**：管理員開啟 `/schedule`「門診診次表」；櫃檯／醫護藥於掛號與候診頁查詢診次（含歷史診次查核）
- **真實入口**：`GET /api/v1/schedule/sessions`（`modules/schedule/controllers/schedule_controller.py` → `list_sessions_use_case.py` → `ScheduleQueryService`）
- **輸入／回傳摘要**：Query `startDate`、`endDate`（上限 90 天）、選填 `roomId`、`practitionerId`、`status` → `200 ClinicSessionListResponseDto`。
- **快取／外部副作用**：唯讀查詢 PostgreSQL，直接回傳歷史快照欄位，無寫入副作用。

```text
操作位置：/schedule 門診診次表，或掛號／候診選擇診次與歷史查詢
├─ 🟣 複用｜[Middleware] 取值：讀取或生成請求 Trace ID 並寫入回應 X-Trace-Id [共用: TraceIdMiddleware] [01_01/D-03]
├─ 🟣 複用｜[Guard] 取值驗證：認證與任一權限守門（CLINIC_SCHEDULE_MANAGE / REGISTRATION_MANAGE / QUEUE_MANAGE / PATIENT_READ，平台回 403）[共用: require_permissions] [01_02/D-06][02_02/D-08]
└─ 🟢 新增｜[Controller] GET /api/v1/schedule/sessions [schedule]（轉交 ListSessionsUseCase）[PRD 02 §4.2]
   ├─ 🟢 新增｜[UseCase] 驗證：UseCase 層防衛性檢查 auth_context.clinic_id 不可為 None（缺漏拋 403 FORBIDDEN）[01_03/D-16]
   ├─ 🟢 新增｜[UseCase] 驗證：檢核 endDate >= startDate 且查詢跨距 <= 90 天（否則回 400 SCHEDULE_DATE_RANGE_INVALID）[02_02/D-10]
   └─ 🟢 新增｜[UseCase] 取值：依日期／診間／主診人員／狀態查詢 clinic_sessions（依 session_date ASC, start_time ASC, room_name_snapshot ASC 排序），直接回傳全部歷史快照欄位與狀態 [02_02/D-02][02_02/D-07][01_01/D-06]
```

### 27｜POST /api/v1/schedule/sessions — 開設單一門診診次（🟢 新增｜✅ `02_02` 實作核實版）
- **操作位置**：診所管理員／負責人於 `/schedule`「門診診次表」開設新診次
- **真實入口**：`POST /api/v1/schedule/sessions`（`modules/schedule/controllers/schedule_controller.py` → `create_session_use_case.py` → `ScheduleCommandService` / `WriteAuditLogUseCase`）
- **輸入／回傳摘要**：`CreateSessionRequestDto` → `201 ClinicSessionMutationResponseDto`（含新建診次與 `practitionerOverlapWarnings`）。
- **快取／外部副作用**：寫入 `clinic_sessions`（受 PG16 Partial `EXCLUDE USING gist` 保護同診間不重疊），同交易寫入 `SCHEDULE_SESSION_CREATED` 安全稽核。

```text
操作位置：管理員／負責人於 /schedule 門診診次表送出開設診次
├─ 🟣 複用｜[Middleware] 取值：讀取或生成請求 Trace ID 並寫入回應 X-Trace-Id [共用: TraceIdMiddleware] [01_01/D-03]
├─ 🟣 複用｜[Middleware] 驗證：CSRF 自訂 Header（X-Requested-With: MedHub，缺漏回 403）[共用: CsrfHeaderMiddleware] [01_02/D-04]
├─ 🟣 複用｜[Guard] 取值驗證：認證與權限守門（CLINIC_SCHEDULE_MANAGE）[共用: require_permissions] [01_02/D-06][02_02/D-08]
└─ 🟢 新增｜[Controller] POST /api/v1/schedule/sessions [schedule]（轉交 CreateSessionUseCase）[PRD 02 §4.2]
   ├─ 🟢 新增｜[UseCase] 驗證：UseCase 層防衛性檢查 auth_context.clinic_id 不可為 None（缺漏拋 403 FORBIDDEN）[01_03/D-16]
   ├─ 🟢 新增｜[UseCase] 開啟單一 UnitOfWork 交易，呼叫 ScheduleCommandService.create_session [01_01/D-12][02_02/D-05][02_02/D-09]
   │  ├─ 🟢 新增｜[Service] 取值驗證：若帶 shiftTemplateId 則查驗班別啟用中（404 / 400 SCHEDULE_SHIFT_INACTIVE）並帶預設名稱與起訖時間；未帶則必自填 shiftName/startTime/endTime [02_02/D-09][02_02/D-10]
   │  ├─ 🟢 新增｜[Service] 驗證：檢核 end_time > start_time（400 SCHEDULE_INVALID_TIME_RANGE）並依 Asia/Taipei 衍生 starts_at / ends_at（TIMESTAMPTZ）[02_02/D-09]
   │  ├─ 🟣 複用｜[Service] 取值驗證：查驗目標診間啟用中（404 / 400 SCHEDULE_ROOM_INACTIVE）與主診人員具 ENCOUNTER_WRITE 資格（400 SCHEDULE_PRACTITIONER_NOT_ELIGIBLE）[共用: StaffQueryService.list_schedulable_practitioners] [02_02/D-04][02_02/D-10]
   │  ├─ 🟢 新增｜[Service] 驗證：預檢同診間非停診重疊診次（409 SCHEDULE_ROOM_TIME_CONFLICT），寫入時再以 PG16 EXCLUDE USING gist 兜底併發（捕捉 ExclusionViolation 轉 409）[02_02/D-05]
   │  ├─ 🟢 新增｜[Service] 取值：查詢同主診人員同時段其他診間非停診診次，組裝 practitionerOverlapWarnings（絕不阻擋）[02_02/D-05]
   │  └─ 🟢 新增｜[Service] 寫入 clinic_sessions（鎖定全欄位快照，status=OPEN, next_sequence_no=0）並組裝 after_data 與 DTO [02_02/D-02][02_02/D-07]
   ├─ 🟣 複用｜[UseCase] 同交易寫入 SCHEDULE_SESSION_CREATED 安全稽核 [共用: WriteAuditLogUseCase] [01_02/D-16][02_02/D-08]
   └─ 🟢 新增｜[UseCase] 提交交易並回傳 201（含 practitionerOverlapWarnings，camelCase）[01_01/D-06]
```

### 28｜PATCH /api/v1/schedule/sessions/{sessionId} — 編輯診次名額與備註（🟢 新增｜✅ `02_02` 實作核實版）
- **操作位置**：診所管理員／負責人調整尚未停診／軟關機之診次名額上限或備註
- **真實入口**：`PATCH /api/v1/schedule/sessions/{sessionId}`（`modules/schedule/controllers/schedule_controller.py` → `update_session_use_case.py` → `ScheduleCommandService` / `WriteAuditLogUseCase`）
- **輸入／回傳摘要**：`UpdateSessionRequestDto`（選填 `maxQuota`［支援傳 `null` 改不限額］、`notes`）→ `200 ClinicSessionDto`。
- **快取／外部副作用**：更新 `clinic_sessions`，同交易寫入 `SCHEDULE_SESSION_UPDATED` 安全稽核。

```text
操作位置：管理員／負責人於 /schedule 編輯單一診次名額上限或備註
├─ 🟣 複用｜[Middleware] 取值：讀取或生成請求 Trace ID 並寫入回應 X-Trace-Id [共用: TraceIdMiddleware] [01_01/D-03]
├─ 🟣 複用｜[Middleware] 驗證：CSRF 自訂 Header（X-Requested-With: MedHub，缺漏回 403）[共用: CsrfHeaderMiddleware] [01_02/D-04]
├─ 🟣 複用｜[Guard] 取值驗證：認證與權限守門（CLINIC_SCHEDULE_MANAGE）[共用: require_permissions] [01_02/D-06][02_02/D-08]
└─ 🟢 新增｜[Controller] PATCH /api/v1/schedule/sessions/{sessionId} [schedule]（轉交 UpdateSessionUseCase）[PRD 02 §4.2]
   ├─ 🟢 新增｜[UseCase] 驗證：UseCase 層防衛性檢查 auth_context.clinic_id 不可為 None（缺漏拋 403 FORBIDDEN）[01_03/D-16]
   ├─ 🟢 新增｜[UseCase] 開啟單一 UnitOfWork 交易，呼叫 ScheduleCommandService.update_session [01_01/D-12][02_02/D-07]
   │  ├─ 🟢 新增｜[Service] 取值驗證：鎖定查詢本診所目標診次（404）並留 before_data；驗證狀態必為 OPEN（SUSPENDED 回 409 SCHEDULE_SESSION_SUSPENDED；CLOSED_FOR_NEW 回 409 SCHEDULE_SESSION_CLOSED）[02_02/D-07]
   │  └─ 🟢 新增｜[Service] 依 model_fields_set 更新 max_quota（>=1 或 null 不限額）與 notes，組裝 after_data 與 DTO [02_02/D-07]
   ├─ 🟣 複用｜[UseCase] 同交易寫入 SCHEDULE_SESSION_UPDATED 安全稽核 [共用: WriteAuditLogUseCase] [01_02/D-16][02_02/D-08]
   └─ 🟢 新增｜[UseCase] 提交交易並回傳 200 ClinicSessionDto（camelCase）[01_01/D-06]
```

### 29｜POST /api/v1/schedule/sessions/{sessionId}/substitute — 整診代診（更換當班主診人員）（🟢 新增｜✅ `02_02` 實作核實版）
- **操作位置**：診所管理員／負責人於 `/schedule` 對某診次執行「整診代診」
- **真實入口**：`POST /api/v1/schedule/sessions/{sessionId}/substitute`（`modules/schedule/controllers/schedule_controller.py` → `substitute_session_practitioner_use_case.py` → `ScheduleCommandService` / `WriteAuditLogUseCase`）
- **輸入／回傳摘要**：`SubstituteSessionPractitionerRequestDto`（`practitionerId`、`reason?`）→ `200 ClinicSessionMutationResponseDto`。
- **快取／外部副作用**：更新 `clinic_sessions` 當班主診人員與快照（預留 `02_03` 同交易連動未看診掛號），同交易寫入 `SCHEDULE_SESSION_SUBSTITUTED` 安全稽核。

```text
操作位置：管理員／負責人於 /schedule 對指定診次執行整診代診
├─ 🟣 複用｜[Middleware] 取值：讀取或生成請求 Trace ID 並寫入回應 X-Trace-Id [共用: TraceIdMiddleware] [01_01/D-03]
├─ 🟣 複用｜[Middleware] 驗證：CSRF 自訂 Header（X-Requested-With: MedHub，缺漏回 403）[共用: CsrfHeaderMiddleware] [01_02/D-04]
├─ 🟣 複用｜[Guard] 取值驗證：認證與權限守門（CLINIC_SCHEDULE_MANAGE；非排班角色回 403）[共用: require_permissions] [01_02/D-06][02_02/D-08]
└─ 🟢 新增｜[Controller] POST /api/v1/schedule/sessions/{sessionId}/substitute [schedule]（轉交 SubstituteSessionPractitionerUseCase）[PRD 02 §4.2]
   ├─ 🟢 新增｜[UseCase] 驗證：UseCase 層防衛性檢查 auth_context.clinic_id 不可為 None（缺漏拋 403 FORBIDDEN）[01_03/D-16]
   ├─ 🟢 新增｜[UseCase] 開啟單一 UnitOfWork 交易，呼叫 ScheduleCommandService.substitute_practitioner [01_01/D-12][02_02/D-07]
   │  ├─ 🟣 複用｜[Service] 取值驗證：鎖定查本診所診次（404）並驗證狀態為 OPEN（非 OPEN 回 409）；檢核新主診人員啟用且具 ENCOUNTER_WRITE 資格（400 SCHEDULE_PRACTITIONER_NOT_ELIGIBLE）[共用: StaffQueryService.list_schedulable_practitioners] [02_02/D-04][02_02/D-07]
   │  ├─ 🟢 新增｜[Service] 取值：查詢新主診人員於同時段他房之非停診診次，組裝 practitionerOverlapWarnings（絕不阻擋）[02_02/D-05]
   │  └─ 🟢 新增｜[Service] 更新 practitioner_id、practitioner_name_snapshot 與 practitioner_role_snapshot，留存前後快照（預留 02_03 同交易掛接未看診掛號連動 TC-030）[02_02/D-02][02_02/D-07]
   ├─ 🟣 複用｜[UseCase] 同交易寫入 SCHEDULE_SESSION_SUBSTITUTED 安全稽核（含前後主診快照與代診原因，對齊 TC-064）[共用: WriteAuditLogUseCase] [01_02/D-16][02_02/D-08]
   └─ 🟢 新增｜[UseCase] 提交交易並回傳 200（含 practitionerOverlapWarnings，camelCase）[01_01/D-06]
```

### 30｜POST /api/v1/schedule/sessions/{sessionId}/suspend — 診次停診（🟢 新增｜✅ `02_02` 實作核實版）
- **操作位置**：診所管理員／負責人於 `/schedule` 對指定診次執行「停診」
- **真實入口**：`POST /api/v1/schedule/sessions/{sessionId}/suspend`（`modules/schedule/controllers/schedule_controller.py` → `suspend_session_use_case.py` → `ScheduleCommandService` / `WriteAuditLogUseCase`）
- **輸入／回傳摘要**：`SuspendSessionRequestDto`（選填 `reason`）→ `200 ClinicSessionDto`。
- **快取／外部副作用**：將 `clinic_sessions.status` 轉 `SUSPENDED` 並自動釋放 PG Partial `EXCLUDE USING gist` 排他鎖（預留 `02_03` 同交易轉預約為暫停待改約），同交易寫入 `SCHEDULE_SESSION_SUSPENDED` 安全稽核。

```text
操作位置：管理員／負責人於 /schedule 對指定診次執行停診並確認
├─ 🟣 複用｜[Middleware] 取值：讀取或生成請求 Trace ID 並寫入回應 X-Trace-Id [共用: TraceIdMiddleware] [01_01/D-03]
├─ 🟣 複用｜[Middleware] 驗證：CSRF 自訂 Header（X-Requested-With: MedHub，缺漏回 403）[共用: CsrfHeaderMiddleware] [01_02/D-04]
├─ 🟣 複用｜[Guard] 取值驗證：認證與權限守門（CLINIC_SCHEDULE_MANAGE；非排班角色回 403）[共用: require_permissions] [01_02/D-06][02_02/D-08]
└─ 🟢 新增｜[Controller] POST /api/v1/schedule/sessions/{sessionId}/suspend [schedule]（轉交 SuspendSessionUseCase）[PRD 02 §4.2]
   ├─ 🟢 新增｜[UseCase] 驗證：UseCase 層防衛性檢查 auth_context.clinic_id 不可為 None（缺漏拋 403 FORBIDDEN）[01_03/D-16]
   ├─ 🟢 新增｜[UseCase] 開啟單一 UnitOfWork 交易，呼叫 ScheduleCommandService.suspend_session [01_01/D-12][02_02/D-07]
   │  ├─ 🟢 新增｜[Service] 取值驗證：鎖定查本診所診次（404）並留 before_data；驗證狀態為 OPEN（已停診回 409 SCHEDULE_SESSION_SUSPENDED；已軟關機回 409 SCHEDULE_SESSION_CLOSED）[02_02/D-07]
   │  └─ 🟢 新增｜[Service] 狀態轉為 SUSPENDED、寫入 suspended_at 與 suspend_reason（自動釋放 PG Partial EXCLUDE USING gist 排他鎖，原時段可另開補診；預留 02_03 同交易掛接預約轉暫停待改約 TC-031）[02_02/D-05][02_02/D-07]
   ├─ 🟣 複用｜[UseCase] 同交易寫入 SCHEDULE_SESSION_SUSPENDED 安全稽核（含停診原因，對齊 TC-064）[共用: WriteAuditLogUseCase] [01_02/D-16][02_02/D-08]
   └─ 🟢 新增｜[UseCase] 提交交易並回傳 200 ClinicSessionDto（camelCase）[01_01/D-06]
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
└─ ⚪ 沿用｜[UseCase] 於現行交易內執行 SELECT clinics FOR UPDATE 鎖定單一診所列，序列化保護高權限政策更新、預設班別首次初始化、交錯優先序變更與週表一鍵套用 [01_03/D-03][01_03/D-06][02_02/D-03][02_02/D-06]
```

### [共用: StaffQueryService.count_active_badged_owners] 有效已綁卡負責人計數（`apps/api/src/medhub_api/modules/staff/services/queries/staff_query_service.py`）
```text
└─ ⚪ 沿用｜[Service] 取值：跨 Boundary 唯讀統計本診所有效且已綁員工卡之 CLINIC_OWNER 人數供 E4 防鎖死判斷 [01_03/D-03][01_03/D-06]
```

### [共用: StaffQueryService.list_schedulable_practitioners] 可開診主診人員查詢與資格核對（`apps/api/src/medhub_api/modules/staff/services/queries/staff_query_service.py`）
```text
├─ 🟢 新增｜[Service] 取值：查詢本診所全部啟用中之 CLINIC 員工、所屬角色與個人權限覆寫 [02_02/D-04][01_03/D-07]
└─ 🟢 新增｜[Service] 驗證：透過 PermissionResolver 解析有效權限，僅回傳持有 ENCOUNTER_WRITE 之主診人員（含 list_schedulable_practitioners 與單筆 get_schedulable_practitioner；對齊 FHIR Practitioner，不寫死 DOCTOR 角色）[02_02/D-04]
```

### [共用: WriteAuditLogUseCase] 不可竄改安全稽核寫入（`apps/api/src/medhub_api/modules/audit/use_cases/commands/write_audit_log_use_case.py`）
```text
├─ 🟢 新增｜[Enum] AuditEventType 新增 PATIENT_*（4 項，02_01）與 SCHEDULE_*（12 項：ROOM / SHIFT_TEMPLATE / WEEKLY_TEMPLATE / SESSION 含代診與停診，02_02）（`modules/audit/enums/audit_event_type.py`）[02_01/D-01][02_01/D-06][02_02/D-08]
└─ ⚪ 沿用｜[UseCase] 於呼叫端同一 UnitOfWork 交易內寫入不可竄改 audit_logs（臨床背景與過敏事件僅收隱私安全摘要，排班營運事件記前後快照供負責人與管理員查閱）[01_02/D-16][02_01/D-06][02_02/D-08]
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

### Migration `0005_clinic_schedule_management`（檔名 `apps/api/alembic/versions/0005_clinic_schedule_management.py`，`02_02`，✅ 實作核實版）

```text
Migration 0005_clinic_schedule_management（down_revision = 0004_patient_clinical_policies）
├─ 🟢 新增｜啟用 PostgreSQL 16 內建擴充 `btree_gist`（CREATE EXTENSION IF NOT EXISTS btree_gist）[02_02/D-05]
├─ 🟢 新增｜獨立 Boundary `modules/schedule/` 四層結構與 `platform`/`auth.guards` 禁依賴 `schedule` `import-linter` 硬契約（33/33 契約全數 KEPT）[02_02/D-01]
├─ 🟢 新增｜表 `clinic_rooms`（診間主檔，軟停用禁硬刪，Partial Unique `uq_clinic_rooms_clinic_active_name` 與排序索引）[02_02/D-01][02_02/D-02]
├─ 🟢 新增｜表 `shift_templates`（完全自訂動態班別：CHECK `end_time > start_time`、`overlap_priority >= 1`、Partial Unique 啟用同名與系統碼，並為既有診所冪等補齊早／午／晚三班）[02_02/D-01][02_02/D-03][02_02/D-09]
├─ 🟢 新增｜表 `weekly_schedule_templates`（每週門診表範本：`practitioner_id` 對齊 FHIR、`day_of_week 1..7`、`default_max_quota >= 1`、啟用同星期班別診間 Partial Unique）[02_02/D-01][02_02/D-04][02_02/D-06]
└─ 🟢 新增｜表 `clinic_sessions`（門診診次主表：全快照鎖歷史、`practitioner_id`、`status` 三態 `OPEN/CLOSED_FOR_NEW/SUSPENDED`、`next_sequence_no >= 0`、`Asia/Taipei` `starts_at/ends_at` 與 `source_weekly_template_id ON DELETE SET NULL`）[02_02/D-01][02_02/D-02][02_02/D-04][02_02/D-07][02_02/D-09]
   └─ 🟢 新增｜Partial Exclusion `ex_clinic_sessions_room_time_no_overlap`（`EXCLUDE USING gist (clinic_id WITH =, room_id WITH =, tstzrange(starts_at, ends_at, '[)') WITH &&) WHERE (status <> 'SUSPENDED')`；刻意不對 `practitioner_id` 加限制以支援多診間彈性，人事工時依打卡／人事班表獨立計算與診間數無關）[02_02/D-05]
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

- **`02_02`**：
  - **內圈工程閉環**：`4/8` 次通過（依序修正 `ruff format`、交錯優先序改採兩兩直接半開區間重疊比對、整合測試改打 `PATCH /api/v1/staff/{id}` 與狀態碼 `400`、`eslint` `no-invalid-void-type` / `exhaustive-deps`、前端 `Badge` 語意 `variant` 型別）。
    - `make check-contracts`：OpenAPI JSON 與自動生成 TS 型別 0 漂移。
    - `make api-check`：`ruff check` 0 誤、`ruff format --check`（309 檔通過）、`pyright`（strict，0 errors / 0 warnings）、`lint-imports`（**33 kept / 0 broken**，含 `schedule` 四層契約、跨模組封裝與 `platform`/`auth.guards` 禁依賴 `schedule`）、`pytest`（**43/43 passed**）。
    - `make web-check`：`eslint` 0 誤、`prettier --check` 全數通過、`tsc --noEmit` 0 誤、`vitest run`（**11 檔 19/19 passed**）、`vite build` 成功。
  - **真實資料庫整合驗證**：於 `deploy/docker-compose.test.yml`（真實 PostgreSQL 16 ＋ Redis 7）驗證 `alembic upgrade head` 執行 Migration `0005`（啟用 `btree_gist` 與 `ex_clinic_sessions_room_time_no_overlap`）＋ `seed_dev`（建立 3 班別／2 診間／2 筆昨日歷史診次），並執行 `MEDHUB_TEST_DATABASE_URL=... uv run pytest tests/integration/test_schedule_management_e2e.py -v` → **4/4 passed**（實證 PG16 `EXCLUDE USING gist` 併發搶開同診間僅 1 筆 `201`、其餘回 `409 SCHEDULE_ROOM_TIME_CONFLICT`）。
  - **外圈真實瀏覽器全量自測**：`1/5` 輪一次全過！重建乾淨容器後執行 `pnpm --dir apps/web test:e2e` 累計全量回歸 **26/26 passed**（`02_01` 19 項 ＋ `02_02` 7 項，零截圖殘留，並已執行 `docker compose -f deploy/docker-compose.test.yml down -v` 清理容器與磁碟區）。
    - `測試案例.md`：累計 **25/25 條 TC（`02_01` 18 條 ＋ `02_02` 7 條：`TC-026`～`TC-029`、`TC-032`～`TC-034`）100% `✅ 通過`**；`⚠️ 特殊備註略過` 0 條；其餘 39 條（`02_03`～`02_04`）標記 `⏭️ 待後續包`。
  - **新增／更新測試清單**：
    - 後端單元：`apps/api/tests/unit/test_schedule_rules.py`（新增）、`apps/api/tests/unit/test_seed_dev_guardrails.py`（更新）
    - 後端整合：`apps/api/tests/integration/test_schedule_management_e2e.py`（新增，4 項全生命週期／週表冪等／越權隔離／Hybrid RBAC＋PG16 併發測試）、`apps/api/tests/integration/auth_test_harness.py`（擴充）
    - 前端單元：`apps/web/src/features/schedule/pages/ScheduleManagementPage.test.tsx`（新增）、`apps/web/src/locales/locales.test.ts`（更新）
    - 真實瀏覽器 E2E：`tests/e2e/prd02/02_02_schedule_management.spec.ts`（新增，7 項測試完整覆蓋 7 條 `02_02` TC、交錯優先序黃色說明框、同主診跨診間溫和提醒、代診／停診補開與稽核留痕）


