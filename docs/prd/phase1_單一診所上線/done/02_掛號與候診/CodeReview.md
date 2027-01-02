# 02：掛號與候診 — Code Review

- **所屬 PRD**：[02_掛號與候診](./02_掛號與候診.md)
- **核實狀態**：`✅ 02_01 ＋ 02_02 ＋ 02_03 實作核實版 ＋ 📝 02_04 設計基準版定稿（全 4/4 批審查完成，待 coding-loop 實作核實）`
- **已收錄開發任務包**：`02_01`（✅ 實作核實版，已合併並歸檔於 `staging` `dev/done/`）、`02_02`（✅ 實作核實版，已合併並歸檔於 `staging` `dev/done/`）、`02_03`（✅ 實作核實版，已合併並歸檔於 `staging` `dev/done/`）、`02_04`（📝 設計基準版定稿，已入 `pending` 待開發）
- **最新更新日期**：2027-01-02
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
  - **仍為 `⏳ 未審核` 之決策條目清單**：無（本範圍 `02_02/D-01` ～ `02_02/D-10` 共 **10/10 條皆為 `✅ 已審核`**）。
- **`02_03`（✅ 實作核實版，API `28`～`30` 升級 ＋ 全新掛號 API `31`～`36` ＋ Migration `0006` 全數核實完成）**：
  - **相對設計基準樹有無改動**：**業務邏輯樹零改動（全部 6 支全新 API、2 支排班連動升級、1 支 `SUSPENDING` 防衛、3 個共用元件樹與 Migration `0006` 皆 100% 依設計基準樹實作，零漏做、零業務偏離）**；實作細節核實補充（無須改樹）：
    - `RegistrationItemDto` 除 `hasClinicalAlert` 防窺布林外，同步附帶 `patientAllergyStatus` 三態列舉（`NOT_ASSESSED`/`NKDA`/`HAS_ALLERGY`，嚴格零過敏原／臨床明文），使前端掛號名單可直接複用 `02_01` 之 `AllergyAlertBadge` 元件呈現一致防窺視覺。
    - `GET /api/v1/registrations` 之模糊查詢參數命名為 `q`（與既有 `GET /api/v1/patients?q=` 全專案慣例一致）。
    - Migration `0006_clinic_registrations.py` 對 `clinic_sessions` 既有約束 `ck_clinic_sessions_status_valid` 執行 `drop_constraint`/`create_check_constraint` 時以 `op.f(...)` 包裝，避免 SQLAlchemy `naming_convention` 重複套用前綴（已於真實 PG16 完成 `upgrade → downgrade → upgrade` 雙向驗證）。
    - `seed_dev.py` 之 `today + 2` 兩場示範診次選用 **晚診（18:30–21:30）**，避免當 `today + 2` 落於下週一時與 `02_02` 週表套用 E2E 產生早／午診撞期，確保全年 365 天零衝突。
    - 錯誤碼翻譯依本專案既定架構歸入 `locales/{zh-TW,en,zh-CN}/common.json`（`errors.schedule.*` / `errors.registration.*`），未另設獨立 `errors.json`。
  - **開發文件.md 是否於實作期異動**：僅依 `coding-loop` 規範更新頂部 `## 開發與自測追蹤清單` 狀態欄（`⬜ 待開發 → ✅ 已實作待自測 → ✅ 自測通過`），未更動任何業務需求與 API 規格。
  - **決策紀錄.md 是否於實作期異動**：否（0 異動）。
  - **測試案例.md 是否於實作期異動**：僅依 `coding-loop` 規範填入 12 條 `02_03` TC（`TC-017`、`TC-030`、`TC-031`、`TC-035`～`TC-042`、`TC-044`）之 `✅ 通過` 實測事實與頂部累計統計，未改動任何測試步驟或預期結果。
  - **仍為 `⏳ 未審核` 之決策條目清單**：無（本範圍 `02_03/D-01` ～ `02_03/D-11` 共 **11/11 條全數 `✅ 已審核`**）。
- **`02_04`（📝 設計基準版定稿，尚待 `coding-loop` 實作核實）**：
  - 全 `4/4` 批審查完成（API `37`～`48`、API `31`/`33` 微擴充與 Migration `0007`）；本範圍 `02_04/D-01` ～ `02_04/D-10` 共 **10/10 條全數 `✅ 已審核`**（PRD 02 累計 **42/42 條全數 `✅ 已審核`**）。

---

## 1. 總覽與業務分類清單

累計收錄 PRD `02_掛號與候診` 第 1 包（`02_01`，12 支 API ✅ 實作核實）、第 2 包（`02_02`，18 支 API ✅ 實作核實）、第 3 包（`02_03`，6 支全新 API ＋ 2 支排班連動升級 ✅ 實作核實）與第 4 包（`02_04`，12 支全新 API ＋ 2 支微擴充 📝 設計基準定稿），累計 **48 支 API**。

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

### 診間、班別與門診排班 → 門診診次、整診代診與停診連動（`02_02` ＋ `02_03` 升級）
- `26｜GET /api/v1/schedule/sessions`｜查詢門診診次清單（單次 90 天上限、直接回傳歷史快照欄位）｜需求依據：`02_02 開發文件 §API #14`｜燈號：`🟢 新增`
- `27｜POST /api/v1/schedule/sessions`｜開設單一診次（範本或自訂時段＋PG16 同診間硬擋＋同主診跨房不擋軟提示）｜需求依據：`02_02 開發文件 §API #15`｜燈號：`🟢 新增`
- `28｜PATCH /api/v1/schedule/sessions/{sessionId}`｜編輯 `OPEN` 診次名額上限與備註（非 `OPEN` 含 `SUSPENDING` 回 `409`）｜需求依據：`02_02 開發文件 §API #16`、`02_03/D-03`｜燈號：`🟢 新增`
- `29｜POST /api/v1/schedule/sessions/{sessionId}/substitute`｜整診代診更換當班主診人員（零改寫掛號自然連動 `TC-030`＋透過 Port 回報 `linkedUnconsultedCount`）｜需求依據：`02_02 開發文件 §API #17`、`02_03 開發文件 §API #1`｜燈號：`🟢 新增`
- `30｜POST /api/v1/schedule/sessions/{sessionId}/suspend`｜診次停診與 `SUSPENDING` 優雅收尾（`SessionSuspendPolicy`＋透過 Port 同交易轉預約為暫停待改約 `TC-031`）｜需求依據：`02_02 開發文件 §API #18`、`02_03 開發文件 §API #2`｜燈號：`🟢 新增`

### 雙軌掛號、原子改掛與退掛 → 掛號查詢與詳情（`02_03`）
- `31｜GET /api/v1/registrations/sessions`｜查詢掛號用診次即時名額摘要（`02_04` 補 `booked`/`checkedIn`/`skipped` 分態人數）｜需求依據：`02_03 開發文件 §API #3`、`02_04/D-03`｜燈號：`🟢 新增`
- `32｜GET /api/v1/registrations`｜查詢掛號清單／停診待改約聯絡清單（防窺零明文＋初／複診策略＋動態／鎖定醫師＋固定排序）｜需求依據：`02_03 開發文件 §API #4`｜燈號：`🟢 新增`
- `33｜GET /api/v1/registrations/{registrationId}`｜取得單筆掛號詳情、改掛歷史軌跡與前端能力顯隱旗標（`02_04` 補 Vital Signs 旗標與看診／未到時間戳，支援 `TC-017`、`TC-018`）｜需求依據：`02_03 開發文件 §API #5`、`02_04/D-02`｜燈號：`🟢 新增`

### 雙軌掛號、原子改掛與退掛 → 雙軌掛號、原子改掛與留痕退掛（`02_03`）
- `34｜POST /api/v1/registrations`｜雙軌建立掛號（預約／現場＋約時與日期防呆＋同診次防重掛＋額滿加號放行＋單調遞增發號）｜需求依據：`02_03 開發文件 §API #6`｜燈號：`🟢 新增`
- `35｜POST /api/v1/registrations/{registrationId}/reschedule`｜單筆併發原子跨診次改掛（UUID 升冪雙鎖防死鎖＋失敗全回滾防兩頭空＋原地更新＋軌跡留痕）｜需求依據：`02_03 開發文件 §API #7`｜燈號：`🟢 新增`
- `36｜POST /api/v1/registrations/{registrationId}/cancel`｜看診前留痕退掛（選填原因、禁硬刪、號序永不回填、看診中與終態回 `409`）｜需求依據：`02_03 開發文件 §API #8`｜燈號：`🟢 新增`

### 生命徵象（Vital Signs）→ 累加量測與覆寫政策（`02_04`）
- `37｜GET /api/v1/registrations/{registrationId}/vital-signs`｜查詢單次就診生命徵象正序時間軸與覆寫能力旗標｜需求依據：`02_04 開發文件 §API #1`｜燈號：`🟢 新增`
- `38｜POST /api/v1/registrations/{registrationId}/vital-signs`｜點擊「`+`」新增累加生命徵象（血壓成對＋生理硬界＋可空 `note`＋零明文稽核）｜需求依據：`02_04 開發文件 §API #2`｜燈號：`🟢 新增`
- `39｜PATCH /api/v1/registrations/{registrationId}/vital-signs/{vitalSignId}`｜醫師依後台覆寫政策修改既有生命徵象（嚴鎖 `ENCOUNTER_WRITE`＋預設禁改 `403`）｜需求依據：`02_04 開發文件 §API #3`｜燈號：`🟢 新增`

### 候診叫號工作台 → 全院總覽、報到分離、接診與完診（`02_04`）
- `40｜GET /api/v1/queue/board`｜候診工作台全院總覽＋選定診次防窺名單與即時 `canCloseSession`｜需求依據：`02_04 開發文件 §API #4`｜燈號：`🟢 新增`
- `41｜POST /api/v1/queue/registrations/{registrationId}/check-in`｜預約病人到場報到（`BOOKED → CHECKED_IN`，終態回 `400`）｜需求依據：`02_04 開發文件 §API #5`｜燈號：`🟢 新增`
- `42｜POST /api/v1/queue/registrations/{registrationId}/start-consultation`｜叫號／醫師接診進入看診中（雙模式策略＋鎖當班主診＋交棒事件）｜需求依據：`02_04 開發文件 §API #6`｜燈號：`🟢 新增`
- `43｜POST /api/v1/queue/registrations/{registrationId}/complete-consultation`｜醫師完成看診推進 `COMPLETED`（鎖初／複診快照＋自動聯動 `SUSPENDING` 收口）｜需求依據：`02_04 開發文件 §API #10`｜燈號：`🟢 新增`

### 候診叫號工作台 → 彈性過號、拉回指定插入與自由插隊（`02_04`）
- `44｜POST /api/v1/queue/registrations/{registrationId}/skip`｜將候診中病人標記過號移入過號區（終態回 `400`）｜需求依據：`02_04 開發文件 §API #7`｜燈號：`🟢 新增`
- `45｜POST /api/v1/queue/registrations/{registrationId}/recall`｜過號拉回候診並自由指定插入順位（診次行鎖＋中點間距＋自動重編）｜需求依據：`02_04 開發文件 §API #8`｜燈號：`🟢 新增`
- `46｜POST /api/v1/queue/registrations/{registrationId}/reorder`｜候診中隨時自由插隊調整順序（診次行鎖＋中點間距＋自動重編）｜需求依據：`02_04 開發文件 §API #9`｜燈號：`🟢 新增`

### 診次軟關機與跨日自動清場 → 單診間收尾與過期結清（`02_04`）
- `47｜POST /api/v1/schedule/sessions/{sessionId}/close`｜結束診次（Server 軟關機 `CLOSED_FOR_NEW`、純醫師限關自診、`BOOKED`/`SKIPPED` 轉 `NO_SHOW`、保留看診中與候診中）｜需求依據：`02_04 開發文件 §API #11`｜燈號：`🟢 新增`
- `48｜POST /api/v1/schedule/sessions/sweep-overdue`｜跨日自動清場端點（與 CLI／`lifespan`/Redis 鎖共用冪等 UseCase，保護看診中草稿與待改約）｜需求依據：`02_04 開發文件 §API #12`｜燈號：`🟢 新增`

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

### 28｜PATCH /api/v1/schedule/sessions/{sessionId} — 編輯診次名額與備註（🟢 新增｜✅ `02_02` ＋ `02_03` 實作核實版）
- **操作位置**：診所管理員／負責人調整尚未停診／停診收尾／軟關機之診次名額上限或備註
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
   │  ├─ 🟢 新增｜[Service] 取值驗證：鎖定查詢本診所目標診次（404）並留 before_data；驗證狀態必為 OPEN（SUSPENDING 回 409 SCHEDULE_SESSION_SUSPENDING；SUSPENDED 回 409 SCHEDULE_SESSION_SUSPENDED；CLOSED_FOR_NEW 回 409 SCHEDULE_SESSION_CLOSED）[02_02/D-07][02_03/D-03]
   │  └─ 🟢 新增｜[Service] 依 model_fields_set 更新 max_quota（>=1 或 null 不限額）與 notes，組裝 after_data 與 DTO [02_02/D-07]
   ├─ 🟣 複用｜[UseCase] 同交易寫入 SCHEDULE_SESSION_UPDATED 安全稽核 [共用: WriteAuditLogUseCase] [01_02/D-16][02_02/D-08]
   └─ 🟢 新增｜[UseCase] 提交交易並回傳 200 ClinicSessionDto（camelCase）[01_01/D-06]
```

### 29｜POST /api/v1/schedule/sessions/{sessionId}/substitute — 整診代診（更換當班主診人員與掛號自然連動）（🟢 新增｜✅ `02_02` ＋ `02_03` 實作核實版）
- **操作位置**：診所管理員／負責人於 `/schedule` 對某診次執行「整診代診」
- **真實入口**：`POST /api/v1/schedule/sessions/{sessionId}/substitute`（`modules/schedule/controllers/schedule_controller.py` → `substitute_session_practitioner_use_case.py` → `ScheduleCommandService` / `SessionRegistrationLifecyclePort` / `WriteAuditLogUseCase`）
- **輸入／回傳摘要**：`SubstituteSessionPractitionerRequestDto`（`practitionerId`、`reason?`）→ `200 ClinicSessionMutationResponseDto`（含 `practitionerOverlapWarnings` 與 `linkedUnconsultedCount`）。
- **快取／外部副作用**：更新 `clinic_sessions` 當班主診人員與快照（未進看診掛號動態連動、已看診鎖原醫師不改寫 `registrations`），同交易寫入 `SCHEDULE_SESSION_SUBSTITUTED` 安全稽核。

```text
操作位置：管理員／負責人於 /schedule 對指定診次執行整診代診
├─ 🟣 複用｜[Middleware] 取值：讀取或生成請求 Trace ID 並寫入回應 X-Trace-Id [共用: TraceIdMiddleware] [01_01/D-03]
├─ 🟣 複用｜[Middleware] 驗證：CSRF 自訂 Header（X-Requested-With: MedHub，缺漏回 403）[共用: CsrfHeaderMiddleware] [01_02/D-04]
├─ 🟣 複用｜[Guard] 取值驗證：認證與權限守門（CLINIC_SCHEDULE_MANAGE；非排班角色回 403）[共用: require_permissions] [01_02/D-06][02_02/D-08]
└─ 🟢 新增｜[Controller] POST /api/v1/schedule/sessions/{sessionId}/substitute [schedule]（轉交 SubstituteSessionPractitionerUseCase）[PRD 02 §4.2]
   ├─ 🟢 新增｜[UseCase] 驗證：UseCase 層防衛性檢查 auth_context.clinic_id 不可為 None（缺漏拋 403 FORBIDDEN）[01_03/D-16]
   ├─ 🟢 新增｜[UseCase] 開啟單一 UnitOfWork 交易，呼叫 ScheduleCommandService.substitute_practitioner [01_01/D-12][02_02/D-07]
   │  ├─ 🟣 複用｜[Service] 取值驗證：鎖定查本診所診次（404）並驗證狀態為 OPEN（SUSPENDING／SUSPENDED／CLOSED_FOR_NEW 皆回對應 409）；檢核新主診人員啟用且具 ENCOUNTER_WRITE 資格（400 SCHEDULE_PRACTITIONER_NOT_ELIGIBLE）[共用: StaffQueryService.list_schedulable_practitioners] [02_02/D-04][02_02/D-07][02_03/D-03]
   │  ├─ 🟢 新增｜[Service] 取值：查詢新主診人員於同時段他房之非停診診次，組裝 practitionerOverlapWarnings（絕不阻擋）[02_02/D-05]
   │  └─ 🟢 新增｜[Service] 更新 practitioner_id、practitioner_name_snapshot 與 practitioner_role_snapshot，留存前後快照（不動掛號表，未進看診自動動態連動、已完成鎖死原醫師 TC-030）[02_02/D-02][02_02/D-07][02_03/D-02]
   ├─ 🟢 新增｜[UseCase] 取值：透過 Port 同交易查詢本診次未看診掛號數 linkedUnconsultedCount [共用: SessionRegistrationLifecyclePort] [02_03/D-01][02_03/D-02]
   ├─ 🟣 複用｜[UseCase] 同交易寫入 SCHEDULE_SESSION_SUBSTITUTED 安全稽核（含前後主診快照、代診原因與 linkedUnconsultedCount，對齊 TC-064）[共用: WriteAuditLogUseCase] [01_02/D-16][02_02/D-08][02_03/D-02]
   └─ 🟢 新增｜[UseCase] 提交交易並回傳 200 ClinicSessionMutationResponseDto（含 practitionerOverlapWarnings 與 linkedUnconsultedCount，camelCase）[01_01/D-06][02_03/D-02]
```

### 30｜POST /api/v1/schedule/sessions/{sessionId}/suspend — 診次停診、優雅收尾與預約轉待改約（🟢 新增｜✅ `02_02` ＋ `02_03` 實作核實版）
- **操作位置**：診所管理員／負責人於 `/schedule` 對指定診次執行「停診」（有看診中病患時經前端二次確認轉優雅停診收尾）
- **真實入口**：`POST /api/v1/schedule/sessions/{sessionId}/suspend`（`modules/schedule/controllers/schedule_controller.py` → `suspend_session_use_case.py` → `ScheduleCommandService` / `SessionSuspendPolicy` / `SessionRegistrationLifecyclePort` / `WriteAuditLogUseCase`）
- **輸入／回傳摘要**：`SuspendSessionRequestDto`（選填 `reason`、`confirmWithActiveConsultation: bool = false`）→ `200 SuspendSessionResponseDto`（`item`、`affectedRegistrationCount`、`inConsultationCount`）。
- **快取／外部副作用**：依 `SessionSuspendPolicy` 將 `clinic_sessions.status` 轉 `SUSPENDED`（立即釋放 PG Partial 排他鎖）或 `SUSPENDING`（續保實體診間鎖待看診歸零收口），同交易透過 Port 將未進診間預約批次轉為 `SUSPENDED_PENDING_RESCHEDULE` 並寫入 `SCHEDULE_SESSION_SUSPENDED` 安全稽核。

```text
操作位置：管理員／負責人於 /schedule 對指定診次執行停診並確認
├─ 🟣 複用｜[Middleware] 取值：讀取或生成請求 Trace ID 並寫入回應 X-Trace-Id [共用: TraceIdMiddleware] [01_01/D-03]
├─ 🟣 複用｜[Middleware] 驗證：CSRF 自訂 Header（X-Requested-With: MedHub，缺漏回 403）[共用: CsrfHeaderMiddleware] [01_02/D-04]
├─ 🟣 複用｜[Guard] 取值驗證：認證與權限守門（CLINIC_SCHEDULE_MANAGE；非排班角色回 403）[共用: require_permissions] [01_02/D-06][02_02/D-08]
└─ 🟢 新增｜[Controller] POST /api/v1/schedule/sessions/{sessionId}/suspend [schedule]（轉交 SuspendSessionUseCase）[PRD 02 §4.2]
   ├─ 🟢 新增｜[UseCase] 驗證：UseCase 層防衛性檢查 auth_context.clinic_id 不可為 None（缺漏拋 403 FORBIDDEN）[01_03/D-16]
   ├─ 🟢 新增｜[UseCase] 開啟單一 UnitOfWork 交易，呼叫 ScheduleCommandService 鎖定診次並驗 OPEN [01_01/D-12][02_02/D-07]
   │  └─ 🟢 新增｜[Service] 取值驗證：鎖定查本診所診次（404）並留 before_data；驗證狀態必為 OPEN（SUSPENDING 回 409 SCHEDULE_SESSION_SUSPENDING；SUSPENDED 回 409 SCHEDULE_SESSION_SUSPENDED；CLOSED_FOR_NEW 回 409 SCHEDULE_SESSION_CLOSED）[02_02/D-07][02_03/D-03]
   ├─ 🟣 複用｜[UseCase] 取值：透過 Port 同交易查詢本診次 in_consultation / pending_unconsulted / completed 計數 [共用: SessionRegistrationLifecyclePort] [02_03/D-01][02_03/D-03]
   ├─ 🟢 新增｜[UseCase] 驗證：交由 SessionSuspendPolicy.decide 判定目標狀態（有看診中且未確認拋 409 SCHEDULE_SESSION_HAS_ACTIVE_CONSULTATION 附計數 details；已確認轉 SUSPENDING；無看診中直轉 SUSPENDED；COMPLETED 永不動）[02_03/D-03]
   ├─ 🟢 新增｜[UseCase] 呼 ScheduleCommandService 寫入診次新狀態（SUSPENDING 續保實體診間 PG 排他鎖；SUSPENDED 自動釋放鎖）、suspended_at 與 suspend_reason [02_02/D-05][02_03/D-03]
   ├─ 🟣 複用｜[UseCase] 透過 Port 同交易委由 registration 執行 SessionSuspensionDispositionPolicy（將未進診間者 BOOKED/CHECKED_IN/SKIPPED 批次轉 SUSPENDED_PENDING_RESCHEDULE，回傳 affectedRegistrationCount，TC-031）[共用: SessionRegistrationLifecyclePort] [02_03/D-01][02_03/D-04]
   ├─ 🟣 複用｜[UseCase] 同交易寫入 SCHEDULE_SESSION_SUSPENDED 安全稽核（含 resultingStatus、affectedRegistrationCount、inConsultationCount 與停診原因，對齊 TC-064）[共用: WriteAuditLogUseCase] [01_02/D-16][02_02/D-08][02_03/D-03]
   └─ 🟢 新增｜[UseCase] 提交交易並回傳 200 SuspendSessionResponseDto（item、affectedRegistrationCount、inConsultationCount，camelCase）[01_01/D-06][02_03/D-03]
```

### 31｜GET /api/v1/registrations/sessions — 掛號用診次即時名額摘要（🟢 新增｜📝 `02_04` 設計基準版［`02_03` 已核實］）
- **操作位置**：櫃檯／醫護／管理員於 `/registrations` 載入可選診次與即時剩餘名額，並提供軟關機確認彈窗分態統計
- **真實入口**：`GET /api/v1/registrations/sessions`（`modules/registration/controllers/registration_controller.py` → `list_registration_sessions_query_use_case.py` → `ScheduleQueryService` / `RegistrationQueryService`）
- **輸入／回傳摘要**：Query `startDate?`、`endDate?`（未傳預設台北今日～+7 天，90 天上限）、`roomId?`、`practitionerId?`、`status?` → `200 RegistrationSessionListResponseDto`（每診次附 `activeCount`、`remainingQuota`、`isFull`、`bookedCount`、`checkedInCount`、`skippedCount`、`pendingRescheduleCount`、`inConsultationCount`、`completedCount`）。
- **快取／外部副作用**：唯讀查詢 PostgreSQL，無寫入副作用。

```text
操作位置：櫃檯／醫護／管理員於 /registrations 載入可選診次與即時剩餘名額
├─ 🟣 複用｜[Middleware] 取值：讀取或生成請求 Trace ID 並寫入回應 X-Trace-Id [共用: TraceIdMiddleware] [01_01/D-03]
├─ 🟣 複用｜[Guard] 取值驗證：認證與任一權限守門（REGISTRATION_MANAGE | QUEUE_MANAGE | CLINIC_SCHEDULE_MANAGE；刻意排除藥師與平台回 403）[共用: require_permissions] [01_02/D-06][02_03/D-10]
└─ 🟢 新增｜[Controller] GET /api/v1/registrations/sessions [registration]（轉交 ListRegistrationSessionsQueryUseCase）[PRD 02 §4.3]
   ├─ 🟢 新增｜[UseCase] 驗證：UseCase 層防衛性檢查 auth_context.clinic_id 不可為 None（403）；補齊台北今日～+7 天預設起訖日，檢核 endDate >= startDate 且 <= 90 天（違規拋 400 REGISTRATION_DATE_RANGE_INVALID）[01_03/D-16][02_03/D-11]
   ├─ 🟣 複用｜[UseCase] 取值：透過 ScheduleQueryService.list_sessions 查詢目標診次快照 [共用: ScheduleQueryService] [02_02/D-01][02_03/D-01]
   └─ 🟢 新增｜[UseCase] 取值：呼叫 RegistrationQueryService 批次聚合各診次掛號統計並回傳 200（camelCase）[01_01/D-06][02_03/D-08][02_04/D-03]
      └─ 🟢 新增｜[Service] 取值：單次 GROUP BY 聚合本診所目標診次之 activeCount（排除 CANCELLED/NO_SHOW）、bookedCount、checkedInCount、skippedCount、pendingRescheduleCount、inConsultationCount、completedCount；計算 remainingQuota（不限額為 null、超額歸 0）與 isFull [02_03/D-08][02_04/D-03]
```

### 32｜GET /api/v1/registrations — 掛號清單／停診待改約聯絡清單（🟢 新增｜✅ `02_03` 實作核實版）
- **操作位置**：櫃檯／醫護／管理員於 `/registrations` 檢視診次名單、病人歷次掛號或「停診待改約聯絡清單」
- **真實入口**：`GET /api/v1/registrations`（`modules/registration/controllers/registration_controller.py` → `list_registrations_query_use_case.py` → `RegistrationQueryService` / `VisitTypeClassifierPolicy`）
- **輸入／回傳摘要**：Query `sessionId?`、`patientId?`、`startDate?`、`endDate?`（90 天上限）、`status?`（支援多選）、`keyword?` → `200 RegistrationListResponseDto`（含病人電話、防窺布林 `hasClinicalAlert`、`visitType`、生效主診與鎖定標記）。
- **快取／外部副作用**：唯讀查詢 PostgreSQL，嚴守防窺零過敏／重大註記明文，無寫入副作用。

```text
操作位置：於 /registrations 檢視指定診次掛號名單、病人歷次掛號或「停診待改約聯絡清單」
├─ 🟣 複用｜[Middleware] 取值：讀取或生成請求 Trace ID 並寫入回應 X-Trace-Id [共用: TraceIdMiddleware] [01_01/D-03]
├─ 🟣 複用｜[Guard] 取值驗證：認證與任一權限守門（REGISTRATION_MANAGE | QUEUE_MANAGE | CLINIC_SCHEDULE_MANAGE；刻意排除藥師與平台回 403）[共用: require_permissions] [01_02/D-06][02_03/D-10]
└─ 🟢 新增｜[Controller] GET /api/v1/registrations [registration]（轉交 ListRegistrationsQueryUseCase）[PRD 02 §4.3]
   ├─ 🟢 新增｜[UseCase] 驗證：UseCase 層防衛性檢查 auth_context.clinic_id 不可為 None（403）；若同時傳 startDate/endDate 驗證 <= 90 天（400 REGISTRATION_DATE_RANGE_INVALID）；去空白正規化 keyword 與狀態清單 [01_03/D-16][02_03/D-11]
   └─ 🟢 新增｜[UseCase] 取值：呼叫 RegistrationQueryService.list_registrations 查詢並回傳 200 RegistrationListResponseDto（camelCase）[01_01/D-06][02_03/D-02][02_03/D-05][02_03/D-10]
      ├─ 🟢 新增｜[Service] 取值：依條件查詢本診所 registrations（單診次依 queue_rank/sequence_no/created_at 升冪；跨診次或待改約清單依 session_date/start_time/sequence_no 升冪），批次透過 ScheduleQueryService 與 PatientQueryService 載入診次快照與病人行政摘要（僅取防窺布林 hasClinicalAlert，嚴禁曝光過敏或重大註記明文）[共用: ScheduleQueryService][共用: PatientQueryService] [02_01/D-06][02_03/D-02][02_03/D-10][02_03/D-11]
      ├─ 🟢 新增｜[Service] 取值：交由 VisitTypeClassifierPolicy 批次判定初／複診（已結案讀 visit_type_snapshot 快照；未結案動態判本診所有無 COMPLETED 紀錄，退掛／No-Show 仍判初診，TC-038）[02_03/D-05]
      └─ 🟢 新增｜[Service] 決定生效主診人員（actual_practitioner_id 非空時回鎖定歷史醫師並標 practitionerLocked=true；為空則動態讀診次當班主診並標 false，守死 TC-030）[02_03/D-02]
```

### 33｜GET /api/v1/registrations/{registrationId} — 單筆掛號詳情、改掛軌跡與能力旗標（🟢 新增｜📝 `02_04` 設計基準版［`02_03` 已核實］）
- **操作位置**：點開任一筆掛號檢視改掛歷史軌跡，或由護理師／醫師於側邊抽屜順手補填初診健康背景與 Vital Signs（`TC-017`、`TC-018`）
- **真實入口**：`GET /api/v1/registrations/{registrationId}`（`modules/registration/controllers/registration_controller.py` → `get_registration_detail_query_use_case.py` → `ClinicQueryService` / `RegistrationQueryService`）
- **輸入／回傳摘要**：Path `registrationId` → `200 RegistrationDetailResponseDto`（含 `item`［補 `consultationStartedAt`、`noShowAt`］、`rescheduleLogs` 與依有效 Permission 及覆寫政策計算之能力顯隱旗標［含 `canViewVitalSigns`、`canAddVitalSigns`、`canEditVitalSigns`］）。
- **快取／外部副作用**：唯讀查詢 PostgreSQL，嚴守防窺零明文，無寫入副作用。

```text
操作位置：點開任一筆掛號檢視改掛軌跡或由護理師／醫師於側邊抽屜編輯初診健康背景與 Vital Signs（TC-017、TC-018）
├─ 🟣 複用｜[Middleware] 取值：讀取或生成請求 Trace ID 並寫入回應 X-Trace-Id [共用: TraceIdMiddleware] [01_01/D-03]
├─ 🟣 複用｜[Guard] 取值驗證：認證與任一權限守門（REGISTRATION_MANAGE | QUEUE_MANAGE | CLINIC_SCHEDULE_MANAGE；純藥師與平台回 403）[共用: require_permissions] [01_02/D-06][02_03/D-10]
└─ 🟢 新增｜[Controller] GET /api/v1/registrations/{registrationId} [registration]（轉交 GetRegistrationDetailQueryUseCase）[PRD 02 §4.3]
   ├─ 🟢 新增｜[UseCase] 驗證：UseCase 層防衛性檢查 auth_context.clinic_id 不可為 None（403）→ 透過 ClinicQueryService.get_policy_snapshot 讀取 allow_doctor_edit_vital_signs，再呼叫 RegistrationQueryService.get_registration_detail [共用: ClinicQueryService] [01_03/D-16][02_01/D-09][02_03/D-10][02_04/D-02]
   │  ├─ 🟢 新增｜[Service] 取值驗證：依 (clinic_id, id) 查詢單筆掛號（跨診所或查無拋 404 RESOURCE_NOT_FOUND）；組裝防窺摘要、初／複診、生效醫師、看診／未到時間戳與時間倒序之 registration_reschedule_logs 改掛軌跡 [02_03/D-02][02_03/D-05][02_03/D-06][02_03/D-10][02_04/D-02]
   │  └─ 🟢 新增｜[Service] 依登入者有效 Permission 與覆寫開關計算前端能力顯隱旗標（canManageRegistration、canView/EditClinicalBackground、canView/EditAllergies、canView/Add/EditVitalSigns，支援 TC-017、TC-018 頁內抽屜複用）[02_03/D-10][02_04/D-02]
   └─ 🟢 新增｜[UseCase] 回傳 200 RegistrationDetailResponseDto（camelCase）[01_01/D-06]
```

### 34｜POST /api/v1/registrations — 雙軌建立掛號、額滿加號與原子遞增發號（🟢 新增｜✅ `02_03` 實作核實版）
- **操作位置**：櫃檯人員／管理員／醫師於 `/registrations` 為已建檔病人建立「預約掛號」或「現場掛號」（含額滿加號二次確認）
- **真實入口**：`POST /api/v1/registrations`（`modules/registration/controllers/registration_controller.py` → `create_registration_use_case.py` → `LockAndAllocateSessionSequenceUseCase` / `PatientQueryService` / `RegistrationCommandService` / `VisitTypeClassifierPolicy` / `WriteAuditLogUseCase`）
- **輸入／回傳摘要**：`CreateRegistrationRequestDto`（`patientId`、`sessionId`、`registrationType`［`APPOINTMENT`/`WALK_IN`］、`appointmentTime?`、`allowOverbook: bool = false`、`notes?`）→ `201 RegistrationItemDto`（含新號序、初／複診、`isOverbooked` 與生效醫師）。
- **快取／外部副作用**：單交易行鎖目標診次並原子遞增 `clinic_sessions.next_sequence_no`，寫入 `registrations`（Partial Unique Index 守死同診次防重掛）與 `REGISTRATION_CREATED` 安全稽核。

```text
操作位置：櫃檯／管理員／醫師於 /registrations 建立預約或現場掛號（TC-035～038、TC-042、TC-044）
├─ 🟣 複用｜[Middleware] 取值：讀取或生成請求 Trace ID 並寫入回應 X-Trace-Id [共用: TraceIdMiddleware] [01_01/D-03]
├─ 🟣 複用｜[Middleware] 驗證：CSRF 自訂 Header（X-Requested-With: MedHub，缺漏回 403）[共用: CsrfHeaderMiddleware] [01_02/D-04]
├─ 🟣 複用｜[Guard] 取值驗證：認證與權限守門（嚴格鎖定 REGISTRATION_MANAGE；純護理師未加開、純藥師與平台一律回 403）[共用: require_permissions] [01_02/D-06][02_03/D-10]
└─ 🟢 新增｜[Controller] POST /api/v1/registrations [registration]（轉交 CreateRegistrationUseCase）[PRD 02 §4.3]
   ├─ 🟢 新增｜[UseCase] 驗證：UseCase 層防衛性檢查 auth_context.clinic_id 不可為 None（403）；預檢 WALK_IN 嚴禁傳入 appointmentTime（違規拋 400 REGISTRATION_APPOINTMENT_TIME_NOT_ALLOWED，TC-044）[01_03/D-16][02_03/D-11]
   ├─ 🟢 新增｜[UseCase] 開啟單一 UnitOfWork 交易，依序完成鎖診次、驗證、配號、寫入與稽核 [01_01/D-12][02_03/D-07]
   │  ├─ 🟣 複用｜[UseCase] 透過 LockAndAllocateSessionSequenceUseCase.lock_sessions_ordered 鎖定目標 clinic_sessions 行（FOR UPDATE；跨診所或查無拋 404）[共用: LockAndAllocateSessionSequenceUseCase] [02_03/D-01][02_03/D-07]
   │  ├─ 🟢 新增｜[UseCase] 驗證：目標診次狀態必為 OPEN（非 OPEN 拋 409 REGISTRATION_SESSION_NOT_OPEN）且 session_date >= 台北今日（過去日期拋 409 REGISTRATION_PAST_SESSION_NOT_ALLOWED；刻意放行今日超時門診）；若有傳 appointmentTime 驗落於 [start_time, end_time)（不符拋 400 REGISTRATION_APPOINTMENT_TIME_OUT_OF_RANGE，TC-044）[02_03/D-04][02_03/D-11]
   │  ├─ 🟣 複用｜[UseCase] 取值驗證：透過 PatientQueryService 驗證病人存在於本診所（跨診所或查無拋 404）[共用: PatientQueryService] [02_01/D-01][02_03/D-01]
   │  ├─ 🟢 新增｜[UseCase] 呼叫 RegistrationCommandService 檢核同診次防重掛與名額資格 [02_03/D-08]
   │  │  └─ 🟢 新增｜[Service] 驗證：查同病人於目標診次無有效掛號（命中拋 409 REGISTRATION_DUPLICATE_IN_SESSION，TC-036）；統計目前有效人數（排除 CANCELLED/NO_SHOW），若 max_quota 非空且 active_count >= max_quota 且未帶 allowOverbook 拋 409 REGISTRATION_SESSION_FULL（附現有人數與上限，TC-037），僅實際滿額放行始算 is_overbooked=true [02_03/D-08]
   │  ├─ 🟣 複用｜[UseCase] 驗證全過後於 UseCase 層呼叫 LockAndAllocateSessionSequenceUseCase.allocate_next_sequence 原子遞增 next_sequence_no += 1（嚴守跨模組寫入不越層，單調遞增永不回填 TC-042）[共用: LockAndAllocateSessionSequenceUseCase] [02_03/D-01][02_03/D-07]
   │  ├─ 🟢 新增｜[UseCase] 傳入新號序呼叫 RegistrationCommandService.create_registration 落庫 [02_03/D-02][02_03/D-08]
   │  │  └─ 🟢 新增｜[Service] 寫入 registrations（APPOINTMENT 初始 BOOKED；WALK_IN 初始 CHECKED_IN 並記 checked_in_at；queue_rank = sequence_no * 1000；actual_practitioner_id=NULL；捕捉 DB Partial Unique Index 衝突兜底轉 409 REGISTRATION_DUPLICATE_IN_SESSION）[02_03/D-02][02_03/D-08]
   │  └─ 🟣 複用｜[UseCase] 同交易寫入 REGISTRATION_CREATED 安全稽核（含 sessionId、patientId、sequenceNo、isOverbooked，零臨床明文）[共用: WriteAuditLogUseCase] [01_02/D-16][02_03/D-10]
   └─ 🟢 新增｜[UseCase] 提交交易、透過 VisitTypeClassifierPolicy 判定初／複診（TC-038）並回傳 201 RegistrationItemDto（camelCase）[01_01/D-06][02_03/D-05]
```

### 35｜POST /api/v1/registrations/{registrationId}/reschedule — 併發原子跨診次改掛與停診待改約改約（🟢 新增｜✅ `02_03` 實作核實版）
- **操作位置**：櫃檯人員／管理員／醫師於 `/registrations` 診次名單或「停診待改約聯絡清單」將單筆掛號改掛至另一診次
- **真實入口**：`POST /api/v1/registrations/{registrationId}/reschedule`（`modules/registration/controllers/registration_controller.py` → `reschedule_registration_use_case.py` → `LockAndAllocateSessionSequenceUseCase` / `RescheduleTargetPolicy` / `RegistrationCommandService` / `WriteAuditLogUseCase`）
- **輸入／回傳摘要**：Path `registrationId` ＋ `RescheduleRegistrationRequestDto`（`targetSessionId`、`appointmentTime?`、`allowOverbook: bool = false`、`reason?`）→ `200 RegistrationDetailResponseDto`（含原地更新後之掛號與新增 `rescheduleLogs` 軌跡）。
- **快取／外部副作用**：單交易以固定 UUID 升冪順序鎖定來源與目標雙診次防死鎖；驗證失敗整筆回滾保原單完好（`TC-041`）；成功則原子遞增目標號序（原診次號序永不回填）、原地更新 `registrations`、新增 `registration_reschedule_logs` 並寫入 `REGISTRATION_RESCHEDULED` 安全稽核。

```text
操作位置：櫃檯／管理員／醫師對單筆掛號或停診待改約掛號執行跨診次改掛（TC-039～042）
├─ 🟣 複用｜[Middleware] 取值：讀取或生成請求 Trace ID 並寫入回應 X-Trace-Id [共用: TraceIdMiddleware] [01_01/D-03]
├─ 🟣 複用｜[Middleware] 驗證：CSRF 自訂 Header（X-Requested-With: MedHub，缺漏回 403）[共用: CsrfHeaderMiddleware] [01_02/D-04]
├─ 🟣 複用｜[Guard] 取值驗證：認證與權限守門（嚴格鎖定 REGISTRATION_MANAGE；非掛號寫入權限回 403）[共用: require_permissions] [01_02/D-06][02_03/D-10]
└─ 🟢 新增｜[Controller] POST /api/v1/registrations/{registrationId}/reschedule [registration]（轉交 RescheduleRegistrationUseCase）[PRD 02 §4.3]
   ├─ 🟢 新增｜[UseCase] 驗證：UseCase 層防衛性檢查 auth_context.clinic_id 不可為 None（403）[01_03/D-16]
   ├─ 🟢 新增｜[UseCase] 開啟單一 UnitOfWork 交易（任一步失敗立即 Rollback 確保原單狀態與原號序 100% 完好不兩頭空，TC-041）[01_01/D-12][02_03/D-07]
   │  ├─ 🟢 新增｜[UseCase] 呼 RegistrationCommandService 預讀原掛號來源診次並擋同診次改掛 [02_03/D-06]
   │  │  └─ 🟢 新增｜[Service] 取值驗證：依 (clinic_id, id) 查掛號取得 source_session_id（404）；若 targetSessionId == source_session_id 拋 400 REGISTRATION_SAME_SESSION_RESCHEDULE [02_03/D-06]
   │  ├─ 🟣 複用｜[UseCase] 透過 LockAndAllocateSessionSequenceUseCase.lock_sessions_ordered 以「固定 UUID 升冪順序（ORDER BY id ASC FOR UPDATE）」一次鎖定來源與目標雙診次徹底防死鎖（任一查無拋 404）[共用: LockAndAllocateSessionSequenceUseCase] [02_03/D-01][02_03/D-07]
   │  ├─ 🟢 新增｜[UseCase] 呼叫 RegistrationCommandService 鎖定掛號並完成狀態機、策略、約時、防重掛與名額全檢核 [02_03/D-04][02_03/D-06][02_03/D-08][02_03/D-09]
   │  │  ├─ 🟢 新增｜[Service] 驗證：FOR UPDATE 鎖定該筆 registration 並覆核 session_id 未漂移；擋 IN_CONSULTATION（409 REGISTRATION_IN_CONSULTATION_LOCKED）與終態 COMPLETED/CANCELLED/NO_SHOW（409 REGISTRATION_TERMINAL_STATE）[02_03/D-07][02_03/D-09]
   │  │  ├─ 🟢 新增｜[Service] 驗證：交由 RescheduleTargetPolicy.validate_target 驗目標診次為 OPEN（非 OPEN 拋 409 REGISTRATION_SESSION_NOT_OPEN），並驗目標 session_date >= 台北今日（過去日期拋 409 REGISTRATION_PAST_SESSION_NOT_ALLOWED；放行今日超時）[02_03/D-04][02_03/D-11]
   │  │  ├─ 🟢 新增｜[Service] 計算目標型別／狀態與約時覆寫：原 CHECKED_IN 且目標同日維持 CHECKED_IN（原 WALK_IN 亦維持 WALK_IN 且禁傳 appointmentTime 回 400）；跨日或其他狀態轉 BOOKED、清 checked_in_at 並將原 WALK_IN 轉 APPOINTMENT；appointmentTime 一律依本次請求覆寫（未傳清空 NULL；有傳必驗落於目標 [start_time, end_time) 否則 400）[02_03/D-06][02_03/D-11]
   │  │  └─ 🟢 新增｜[Service] 驗證：查目標診次無同病人重複有效掛號（409 REGISTRATION_DUPLICATE_IN_SESSION）；依目標目前有效人數驗 max_quota（滿額且未帶 allowOverbook 拋 409 REGISTRATION_SESSION_FULL），並依目標是否真實滿額重算 is_overbooked [02_03/D-08]
   │  ├─ 🟣 複用｜[UseCase] 驗證全過後於 UseCase 層呼叫 LockAndAllocateSessionSequenceUseCase.allocate_next_sequence 原子遞增目標診次 next_sequence_no += 1（原診次號序永不回填，TC-042）[共用: LockAndAllocateSessionSequenceUseCase] [02_03/D-01][02_03/D-07]
   │  ├─ 🟢 新增｜[UseCase] 傳入新號序呼叫 RegistrationCommandService.apply_reschedule 原地更新並寫改掛軌跡 [02_03/D-06][02_03/D-08]
   │  │  └─ 🟢 新增｜[Service] 原地更新同筆 registrations（換 session_id、sequence_no、重設 queue_rank = new_seq * 1000、清 suspended_at、保留原 notes；捕捉 DB Partial Unique Index 衝突轉 409）並寫入 registration_reschedule_logs 前後診次快照與選填 reason（TC-039、TC-040）[02_03/D-06][02_03/D-08]
   │  └─ 🟣 複用｜[UseCase] 同交易寫入 REGISTRATION_RESCHEDULED 安全稽核（含前後診次、前後號序、isOverbooked 與 reason，零臨床明文）[共用: WriteAuditLogUseCase] [01_02/D-16][02_03/D-10]
   └─ 🟢 新增｜[UseCase] 提交交易、透過 RegistrationQueryService 載入最新詳情與改掛軌跡並回傳 200 RegistrationDetailResponseDto（camelCase）[01_01/D-06][02_03/D-06]
```

### 36｜POST /api/v1/registrations/{registrationId}/cancel — 留痕退掛（🟢 新增｜✅ `02_03` 實作核實版）
- **操作位置**：櫃檯人員／管理員／醫師於 `/registrations` 診次名單或「停診待改約聯絡清單」將看診前之掛號執行退掛（選填原因）
- **真實入口**：`POST /api/v1/registrations/{registrationId}/cancel`（`modules/registration/controllers/registration_controller.py` → `cancel_registration_use_case.py` → `RegistrationCommandService` / `WriteAuditLogUseCase`）
- **輸入／回傳摘要**：Path `registrationId` ＋ `CancelRegistrationRequestDto`（選填 `reason?` 上限 200 字）→ `200 RegistrationItemDto`（狀態 `CANCELLED` 與退掛留痕欄位）。
- **快取／外部副作用**：單交易鎖定該筆掛號原地標記 `CANCELLED`（嚴禁硬刪、不回填原診次號序、立即釋放該診次有效名額與同診次防重掛鎖）並寫入 `REGISTRATION_CANCELLED` 安全稽核。

```text
操作位置：櫃檯／管理員／醫師將看診前掛號執行留痕退掛（TC-036、TC-040、TC-042；供 02_04 沿用）
├─ 🟣 複用｜[Middleware] 取值：讀取或生成請求 Trace ID 並寫入回應 X-Trace-Id [共用: TraceIdMiddleware] [01_01/D-03]
├─ 🟣 複用｜[Middleware] 驗證：CSRF 自訂 Header（X-Requested-With: MedHub，缺漏回 403）[共用: CsrfHeaderMiddleware] [01_02/D-04]
├─ 🟣 複用｜[Guard] 取值驗證：認證與權限守門（嚴格鎖定 REGISTRATION_MANAGE；非掛號寫入權限回 403）[共用: require_permissions] [01_02/D-06][02_03/D-10]
└─ 🟢 新增｜[Controller] POST /api/v1/registrations/{registrationId}/cancel [registration]（轉交 CancelRegistrationUseCase）[PRD 02 §4.3]
   ├─ 🟢 新增｜[UseCase] 驗證：UseCase 層防衛性檢查 auth_context.clinic_id 不可為 None（403）[01_03/D-16]
   ├─ 🟢 新增｜[UseCase] 開啟單一 UnitOfWork 交易，呼叫 RegistrationCommandService.cancel_registration [01_01/D-12][02_03/D-09]
   │  ├─ 🟢 新增｜[Service] 取值驗證：FOR UPDATE 鎖定本診所目標 registration（跨診所或查無拋 404）；擋 IN_CONSULTATION（409 REGISTRATION_IN_CONSULTATION_LOCKED）與終態 COMPLETED/CANCELLED/NO_SHOW（409 REGISTRATION_TERMINAL_STATE）[02_03/D-09]
   │  └─ 🟢 新增｜[Service] 原地更新 status=CANCELLED，寫入 cancelled_at、cancelled_by_user_id、cancelled_by_name_snapshot 與去空白之選填 cancel_reason（嚴禁物理硬刪，不回填原診次 next_sequence_no，釋放有效名額與同診次重掛鎖）[02_03/D-07][02_03/D-08][02_03/D-09]
   ├─ 🟣 複用｜[UseCase] 同交易寫入 REGISTRATION_CANCELLED 安全稽核（含原狀態、診次、號序與退掛原因，零臨床明文）[共用: WriteAuditLogUseCase] [01_02/D-16][02_03/D-10]
   └─ 🟢 新增｜[UseCase] 提交交易並組裝回傳 200 RegistrationItemDto（camelCase）[01_01/D-06][02_03/D-09]
```

### 37｜GET /api/v1/registrations/{registrationId}/vital-signs — 查詢單次就診生命徵象累加清單與覆寫能力旗標（🟢 新增｜📝 `02_04` 設計基準版）
- **操作位置**：醫／護／藥於 `/queue` 候診側欄或 `/registrations` 掛號抽屜檢視該次就診 Vital Signs（`TC-019`～`TC-021`）
- **真實入口**：`GET /api/v1/registrations/{registrationId}/vital-signs`（`modules/vitals/controllers/vitals_controller.py` → `list_visit_vital_signs_query_use_case.py` → `RegistrationQueryService` / `ClinicQueryService` / `VitalSignQueryService`）
- **輸入／回傳摘要**：Path `registrationId` → `200 VitalSignListResponseDto`（`items` 依 `measuredAt ASC, createdAt ASC` 正序排列、`allowDoctorEditVitalSigns`、`canAddVitalSigns`、`canEditVitalSigns`）。
- **快取／外部副作用**：唯讀查詢 PostgreSQL，無寫入副作用。

```text
操作位置：醫／護／藥於 /queue 候診側欄或 /registrations 掛號抽屜檢視該次就診 Vital Signs（TC-019～021）
├─ 🟣 複用｜[Middleware] 取值：讀取或生成請求 Trace ID 並寫入回應 X-Trace-Id [共用: TraceIdMiddleware] [01_01/D-03]
├─ 🟣 複用｜[Guard] 取值驗證：認證與任一臨床權限守門（CLINICAL_BACKGROUND_EDIT | ENCOUNTER_READ；純櫃檯／管理員／平台回 403）[共用: require_permissions] [01_02/D-06][02_04/D-02]
└─ 🟢 新增｜[Controller] GET /api/v1/registrations/{registrationId}/vital-signs [vitals]（轉交 ListVisitVitalSignsQueryUseCase）[PRD 02 §4.1][PRD 03 §4.3]
   ├─ 🟢 新增｜[UseCase] 驗證：防衛性檢查 auth_context.clinic_id 不可為 None（缺漏拋 403 FORBIDDEN）[01_03/D-16]
   ├─ 🟣 複用｜[UseCase] 取值驗證：透過 RegistrationQueryService 確認掛號歸屬本診所（跨診所或查無拋 404）[共用: RegistrationQueryService] [02_03/D-01][02_04/D-01]
   ├─ 🟣 複用｜[UseCase] 取值：透過 ClinicQueryService.get_policy_snapshot 讀取 allow_doctor_edit_vital_signs 開關 [共用: ClinicQueryService] [02_01/D-09][02_04/D-02]
   └─ 🟢 新增｜[UseCase] 取值：呼叫 VitalSignQueryService.list_by_registration 查詢正序時間軸並組裝能力旗標回傳 200（camelCase）[01_01/D-06][02_04/D-01][02_04/D-02]
      └─ 🟢 新增｜[Service] 取值：依 (clinic_id, registration_id) 按 measured_at ASC, created_at ASC 查詢 visit_vital_signs，依登入者權限與政策開關算出 canAddVitalSigns（CLINICAL_BACKGROUND_EDIT | ENCOUNTER_WRITE）與 canEditVitalSigns（allowDoctorEditVitalSigns && ENCOUNTER_WRITE）[02_04/D-01][02_04/D-02]
```

### 38｜POST /api/v1/registrations/{registrationId}/vital-signs — 點擊「`+`」新增累加生命徵象（🟢 新增｜📝 `02_04` 設計基準版）
- **操作位置**：護理師／醫師（含兼任 `櫃檯＋護理師`）點「`+`」新增一筆血壓／耳溫等生命徵象（`TC-018`～`TC-020`、`TC-022`、`TC-059`）
- **真實入口**：`POST /api/v1/registrations/{registrationId}/vital-signs`（`modules/vitals/controllers/vitals_controller.py` → `create_visit_vital_sign_use_case.py` → `RegistrationQueryService` / `VitalSignCommandService` / `WriteAuditLogUseCase`）
- **輸入／回傳摘要**：Path `registrationId` ＋ `CreateVitalSignRequestDto`（8 項選填指標、`extraMeasurements?`、可空 `note?`、`measuredAt?`）→ `201 VitalSignItemDto`。
- **快取／外部副作用**：單交易新增一列 `visit_vital_signs`（絕不覆蓋前筆），同交易寫入 `VITAL_SIGN_RECORDED` 隱私安全稽核（零數值與 `note` 明文）。

```text
操作位置：護理師／醫師（含兼任櫃檯＋護理師）點「+」新增一筆血壓／耳溫等生命徵象（TC-018～020、TC-022、TC-059）
├─ 🟣 複用｜[Middleware] 取值：讀取或生成請求 Trace ID 並寫入回應 X-Trace-Id [共用: TraceIdMiddleware] [01_01/D-03]
├─ 🟣 複用｜[Middleware] 驗證：CSRF 自訂 Header（X-Requested-With: MedHub，缺漏回 403）[共用: CsrfHeaderMiddleware] [01_02/D-04]
├─ 🟣 複用｜[Guard] 取值驗證：認證與臨床寫入權限守門（CLINICAL_BACKGROUND_EDIT | ENCOUNTER_WRITE；純櫃檯／藥師／平台回 403）[共用: require_permissions] [01_02/D-06][02_04/D-02]
└─ 🟢 新增｜[Controller] POST /api/v1/registrations/{registrationId}/vital-signs [vitals]（轉交 CreateVisitVitalSignUseCase）[PRD 02 §4.1][PRD 03 §4.3]
   ├─ 🟢 新增｜[UseCase] 驗證：防衛性檢查 auth_context.clinic_id 不可為 None（403）；開啟單一 UnitOfWork 交易 [01_03/D-16][01_01/D-12]
   ├─ 🟣 複用｜[UseCase] 取值驗證：透過 RegistrationQueryService 查本診所掛號摘要（404）並取得 patient_id 與目前 status [共用: RegistrationQueryService] [02_03/D-01][02_04/D-01]
   ├─ 🟢 新增｜[UseCase] 呼叫 VitalSignCommandService.create_vital_sign 驗證並新增一列快照 [02_04/D-01]
   │  ├─ 🟢 新增｜[Service] 驗證：掛號不可為終態（COMPLETED/CANCELLED/NO_SHOW 拋 409 VITAL_SIGNS_REGISTRATION_LOCKED；軟關機／停診收尾下之候診與看診中一律放行 TC-059）[02_04/D-01]
   │  ├─ 🟢 新增｜[Service] 驗證：去空白正規化 note（允許 null）；驗至少填寫 1 項量測值（400 VITAL_SIGNS_EMPTY_MEASUREMENT）、血壓須成對且收縮壓 > 舒張壓、各指標落於生理合理硬界（400 VITAL_SIGNS_INVALID_VALUE）[02_04/D-01]
   │  └─ 🟢 新增｜[Service] 寫入 visit_vital_signs 新列（自動記 measured_at、recorded_by_user_id 與 recorded_by_name_snapshot；絕不覆蓋前筆，TC-020）[02_04/D-01]
   ├─ 🟣 複用｜[UseCase] 同交易寫入 VITAL_SIGN_RECORDED 隱私安全稽核（僅記 registrationId、vitalSignId 與已填欄位鍵名清單，嚴禁數值與 note 明文）[共用: WriteAuditLogUseCase] [01_02/D-16][02_04/D-02]
   └─ 🟢 新增｜[UseCase] 提交交易並回傳 201 VitalSignItemDto（camelCase）[01_01/D-06]
```

### 39｜PATCH /api/v1/registrations/{registrationId}/vital-signs/{vitalSignId} — 醫師依後台政策開關覆寫既有生命徵象（🟢 新增｜📝 `02_04` 設計基準版）
- **操作位置**：醫師於後台開啟「允許醫師直接修改既有 Vital Signs」時，直接修正既有量測紀錄（`TC-021`）
- **真實入口**：`PATCH /api/v1/registrations/{registrationId}/vital-signs/{vitalSignId}`（`modules/vitals/controllers/vitals_controller.py` → `update_visit_vital_sign_use_case.py` → `ClinicQueryService` / `RegistrationQueryService` / `VitalSignCommandService` / `WriteAuditLogUseCase`）
- **輸入／回傳摘要**：Path `registrationId`、`vitalSignId` ＋ `UpdateVitalSignRequestDto`（部分欄位更新）→ `200 VitalSignItemDto`（保留原始 `recordedBy*`，補記 `updatedBy*` 與 `updatedAt`）。
- **快取／外部副作用**：單交易更新目標 `visit_vital_signs` 列並寫入 `VITAL_SIGN_UPDATED` 隱私安全稽核（零數值與 `note` 明文）。

```text
操作位置：醫師於後台開啟「允許醫師直接修改既有 Vital Signs」時，直接修正既有量測紀錄（TC-021）
├─ 🟣 複用｜[Middleware] 取值：讀取或生成請求 Trace ID 並寫入回應 X-Trace-Id [共用: TraceIdMiddleware] [01_01/D-03]
├─ 🟣 複用｜[Middleware] 驗證：CSRF 自訂 Header（X-Requested-With: MedHub，缺漏回 403）[共用: CsrfHeaderMiddleware] [01_02/D-04]
├─ 🟣 複用｜[Guard] 取值驗證：認證與法定醫師權限守門（嚴格鎖定 ENCOUNTER_WRITE；護理師／櫃檯／藥師／平台一律回 403）[共用: require_permissions] [01_02/D-06][02_04/D-02]
└─ 🟢 新增｜[Controller] PATCH /api/v1/registrations/{registrationId}/vital-signs/{vitalSignId} [vitals]（轉交 UpdateVisitVitalSignUseCase）[PRD 02 §4.1][PRD 03 §4.3]
   ├─ 🟢 新增｜[UseCase] 驗證：防衛性檢查 auth_context.clinic_id 不可為 None（403）；開啟單一 UnitOfWork 交易 [01_03/D-16][01_01/D-12]
   ├─ 🟣 複用｜[UseCase] 取值驗證：透過 ClinicQueryService.get_policy_snapshot 檢核 allow_doctor_edit_vital_signs，預設關閉時拋 403 VITAL_SIGNS_OVERWRITE_DISABLED（TC-021）[共用: ClinicQueryService] [02_01/D-09][02_04/D-02]
   ├─ 🟣 複用｜[UseCase] 取值驗證：透過 RegistrationQueryService 驗證本診所掛號歸屬與非終態（404 / 409）[共用: RegistrationQueryService] [02_03/D-01][02_04/D-01]
   ├─ 🟢 新增｜[UseCase] 呼叫 VitalSignCommandService.update_vital_sign 鎖定並更新目標紀錄 [02_04/D-01][02_04/D-02]
   │  ├─ 🟢 新增｜[Service] 取值驗證：FOR UPDATE 鎖定同診所同掛號之 vitalSignId（404）；依 model_fields_set 套用新值並重跑至少 1 項數值、血壓成對與生理硬界驗證（400）[02_04/D-01][02_04/D-02]
   │  └─ 🟢 新增｜[Service] 更新欄位與 updated_by_user_id / updated_by_name_snapshot / updated_at（保留原始 recorded_by_* 絕不竄改，TC-021）[02_04/D-02]
   ├─ 🟣 複用｜[UseCase] 同交易寫入 VITAL_SIGN_UPDATED 隱私安全稽核（僅記變動欄位鍵名，零數值與 note 明文）[共用: WriteAuditLogUseCase] [01_02/D-16][02_04/D-02]
   └─ 🟢 新增｜[UseCase] 提交交易並回傳 200 VitalSignItemDto（camelCase）[01_01/D-06]
```

### 40｜GET /api/v1/queue/board — 候診工作台全院總覽＋單診次候診名單（🟢 新增｜📝 `02_04` 設計基準版）
- **操作位置**：櫃檯／護理師／醫師／管理員／負責人於 `/queue` 切換「全院總覽」與「各診間候診清單」（`TC-023`、`TC-047`、`TC-056`、`TC-060`、`TC-062`）
- **真實入口**：`GET /api/v1/queue/board`（`modules/registration/controllers/queue_controller.py` → `get_queue_board_query_use_case.py` → `ClinicQueryService` / `ScheduleQueryService` / `QueueQueryService`）
- **輸入／回傳摘要**：Query `sessionDate?`（未傳預設台北今日）、`sessionId?` → `200 QueueBoardResponseDto`（含全院各診間摘要＋即時 `canCloseSession`、`outpatientWorkflowMode`、`allowDoctorEditVitalSigns`、選定診次防窺名單與前端能力旗標）。
- **快取／外部副作用**：唯讀查詢 PostgreSQL，嚴守防窺零過敏／重大註記明文，無寫入副作用。

```text
操作位置：櫃檯／護理師／醫師／管理員／負責人於 /queue 切換「全院總覽」與「各診間候診清單」（TC-023、TC-047、TC-056、TC-060、TC-062）
├─ 🟣 複用｜[Middleware] 取值：讀取或生成請求 Trace ID 並寫入回應 X-Trace-Id [共用: TraceIdMiddleware] [01_01/D-03]
├─ 🟣 複用｜[Guard] 取值驗證：認證與任一權限守門（QUEUE_MANAGE | REGISTRATION_MANAGE；嚴格排除純藥師與平台回 403）[共用: require_permissions] [01_02/D-06][02_04/D-03]
└─ 🟢 新增｜[Controller] GET /api/v1/queue/board [registration]（轉交 GetQueueBoardQueryUseCase）[PRD 02 §4.4]
   ├─ 🟢 新增｜[UseCase] 驗證：防衛性檢查 auth_context.clinic_id 不可為 None（403）；sessionDate 未傳預設台北今日 [01_03/D-16][02_04/D-03]
   ├─ 🟣 複用｜[UseCase] 取值：透過 ClinicQueryService.get_policy_snapshot 讀取 outpatient_workflow_mode 與 allow_doctor_edit_vital_signs [共用: ClinicQueryService] [02_01/D-09][02_04/D-03]
   ├─ 🟣 複用｜[UseCase] 取值：透過 ScheduleQueryService.list_sessions 查詢目標日期所有非 SUSPENDED 診次（含 OPEN / CLOSED_FOR_NEW / SUSPENDING）[共用: ScheduleQueryService] [02_02/D-01][02_04/D-03]
   └─ 🟢 新增｜[UseCase] 取值：呼叫 QueueQueryService.build_board 組裝全院摘要、指定診次名單與前端能力旗標回傳 200（camelCase）[01_01/D-06][02_04/D-03][02_04/D-08]
      ├─ 🟢 新增｜[Service] 取值：批次聚合各診次 booked/checkedIn/skipped/inConsultation/completed 人數與目前看診中簡稱（防窺零明文），並透過 SessionCloseScopePolicy 即時算出各診次 canCloseSession [02_04/D-03][02_04/D-08]
      └─ 🟢 新增｜[Service] 取值：載入選定診次完整掛號（依 queue_rank ASC, sequence_no ASC, created_at ASC；僅露 hasClinicalAlert／patientAllergyStatus 防窺零明文）、初／複診與生效主診，並組裝 capabilities 旗標 [02_03/D-02][02_03/D-05][02_04/D-03]
```

### 41｜POST /api/v1/queue/registrations/{registrationId}/check-in — 預約病人到場報到（🟢 新增｜📝 `02_04` 設計基準版）
- **操作位置**：櫃檯／護理師／醫師於 `/queue` 對已預約（`BOOKED`）病人點「報到」（`TC-045`、`TC-053`）
- **真實入口**：`POST /api/v1/queue/registrations/{registrationId}/check-in`（`modules/registration/controllers/queue_controller.py` → `check_in_registration_use_case.py` → `QueueCommandService` / `WriteAuditLogUseCase`）
- **輸入／回傳摘要**：Path `registrationId` → `200 RegistrationItemDto`（狀態轉 `CHECKED_IN` 並記 `checkedInAt`）。
- **快取／外部副作用**：單交易更新 `registrations` 狀態並寫入 `QUEUE_CHECKED_IN` 安全稽核。

```text
操作位置：櫃檯／護理師／醫師於 /queue 對已預約（BOOKED）病人點「報到」（TC-045、TC-053）
├─ 🟣 複用｜[Middleware] 取值：讀取或生成請求 Trace ID 並寫入回應 X-Trace-Id [共用: TraceIdMiddleware] [01_01/D-03]
├─ 🟣 複用｜[Middleware] 驗證：CSRF 自訂 Header（X-Requested-With: MedHub，缺漏回 403）[共用: CsrfHeaderMiddleware] [01_02/D-04]
├─ 🟣 複用｜[Guard] 取值驗證：認證與任一權限守門（QUEUE_MANAGE | REGISTRATION_MANAGE；純藥師與平台回 403）[共用: require_permissions] [01_02/D-06][02_04/D-04]
└─ 🟢 新增｜[Controller] POST /api/v1/queue/registrations/{registrationId}/check-in [registration]（轉交 CheckInRegistrationUseCase）[PRD 02 §4.4]
   ├─ 🟢 新增｜[UseCase] 驗證：防衛性檢查 auth_context.clinic_id 不可為 None（403）；開啟單一 UnitOfWork 交易 [01_03/D-16][01_01/D-12]
   ├─ 🟢 新增｜[UseCase] 呼叫 QueueCommandService.check_in 驗證狀態與診次並轉 CHECKED_IN [02_04/D-04][02_04/D-05]
   │  ├─ 🟢 新增｜[Service] 取值驗證：FOR UPDATE 鎖定本診所掛號（404）；僅允 status == BOOKED（終態 COMPLETED/CANCELLED/NO_SHOW 與其他狀態一律拋 400 QUEUE_INVALID_STATE_TRANSITION，TC-053）[02_04/D-04][02_04/D-05]
   │  ├─ 🟣 複用｜[Service] 取值驗證：透過 ScheduleQueryService 查診次狀態，SUSPENDED / SUSPENDING 拋 400 QUEUE_SESSION_NOT_AVAILABLE [共用: ScheduleQueryService] [02_02/D-01][02_04/D-04]
   │  └─ 🟢 新增｜[Service] 更新 status = CHECKED_IN、寫入 checked_in_at（保留既有 queue_rank）[02_04/D-04]
   ├─ 🟣 複用｜[UseCase] 同交易寫入 QUEUE_CHECKED_IN 安全稽核（零臨床明文）[共用: WriteAuditLogUseCase] [01_02/D-16][02_04/D-10]
   └─ 🟢 新增｜[UseCase] 提交交易並回傳 200 RegistrationItemDto（camelCase）[01_01/D-06]
```

### 42｜POST /api/v1/queue/registrations/{registrationId}/start-consultation — 叫號／醫師接診進入看診中（🟢 新增｜📝 `02_04` 設計基準版）
- **操作位置**：櫃檯／護理師／醫師執行叫號接診進入看診中（含忽略報到模式一人診所直接接診，`TC-045`、`TC-046`、`TC-048`、`TC-053`、`TC-059`）
- **真實入口**：`POST /api/v1/queue/registrations/{registrationId}/start-consultation`（`modules/registration/controllers/queue_controller.py` → `start_consultation_use_case.py` → `ClinicQueryService` / `OutpatientCheckInTransitionPolicy` / `QueueCommandService` / `WriteAuditLogUseCase`）
- **輸入／回傳摘要**：Path `registrationId` → `200 RegistrationItemDto`（轉 `IN_CONSULTATION`、鎖定當班主診 `practitionerLocked=true` 並記 `consultationStartedAt`）。
- **快取／外部副作用**：單交易更新 `registrations` 並寫入 `QUEUE_CONSULTATION_STARTED` 稽核；提交後透過 `InMemoryEventBus` 發布 `RegistrationConsultationStartedEvent` 交棒 PRD `03`。

```text
操作位置：櫃檯／護理師／醫師執行叫號接診進入看診中（含忽略報到模式一人診所直接接診，TC-045、TC-046、TC-048、TC-053、TC-059）
├─ 🟣 複用｜[Middleware] 取值：讀取或生成請求 Trace ID 並寫入回應 X-Trace-Id [共用: TraceIdMiddleware] [01_01/D-03]
├─ 🟣 複用｜[Middleware] 驗證：CSRF 自訂 Header（X-Requested-With: MedHub，缺漏回 403）[共用: CsrfHeaderMiddleware] [01_02/D-04]
├─ 🟣 複用｜[Guard] 取值驗證：認證與權限守門（QUEUE_MANAGE；開放櫃檯／護理師／醫師協作叫號，藥師與平台回 403）[共用: require_permissions] [01_02/D-06][02_04/D-04]
└─ 🟢 新增｜[Controller] POST /api/v1/queue/registrations/{registrationId}/start-consultation [registration]（轉交 StartConsultationUseCase）[PRD 02 §4.4]
   ├─ 🟢 新增｜[UseCase] 驗證：防衛性檢查 auth_context.clinic_id 不可為 None（403）；開啟單一 UnitOfWork 交易 [01_03/D-16][01_01/D-12]
   ├─ 🟣 複用｜[UseCase] 取值：透過 ClinicQueryService.get_policy_snapshot 讀取診所 outpatient_workflow_mode [共用: ClinicQueryService] [02_01/D-09][02_04/D-04]
   ├─ 🟢 新增｜[UseCase] 呼叫 QueueCommandService.start_consultation 依策略驗證、轉看診中並鎖當班主診 [02_04/D-04][02_04/D-05]
   │  ├─ 🟢 新增｜[Service] 取值驗證：FOR UPDATE 鎖定本診所掛號（404）並透過 ScheduleQueryService 查診次（放行 OPEN 與 CLOSED_FOR_NEW 守死 TC-059；SUSPENDED / SUSPENDING 拋 400 QUEUE_SESSION_NOT_AVAILABLE）[共用: ScheduleQueryService] [02_04/D-04]
   │  ├─ 🟢 新增｜[Service] 驗證：交由 OutpatientCheckInTransitionPolicy 依 outpatient_workflow_mode 判定（STRICT_SEPARATED 擋 BOOKED 拋 400 QUEUE_CHECK_IN_REQUIRED；ALLOW_SKIP_CHECKIN 放行 BOOKED 並自動補 checked_in_at；其餘狀態與終態一律拋 400 QUEUE_INVALID_STATE_TRANSITION）[02_04/D-04][02_04/D-05]
   │  └─ 🟢 新增｜[Service] 寫入 status = IN_CONSULTATION、consultation_started_at，並從診次複製鎖定 actual_practitioner_id / name_snapshot / role_snapshot（鎖當班主診而非按按鈕者，守死 E8 TC-030）[02_03/D-02][02_04/D-04]
   ├─ 🟣 複用｜[UseCase] 同交易寫入 QUEUE_CONSULTATION_STARTED 安全稽核（含是否略過報到、鎖定主診快照，零臨床明文）[共用: WriteAuditLogUseCase] [01_02/D-16][02_04/D-10]
   └─ 🟢 新增｜[UseCase] 提交交易、透過 InMemoryEventBus 發布 RegistrationConsultationStartedEvent 作為交棒 PRD 03 起點，回傳 200 RegistrationItemDto（camelCase）[01_01/D-06][01_01/D-13][02_04/D-04]
```

### 43｜POST /api/v1/queue/registrations/{registrationId}/complete-consultation — 醫師完成看診推進狀態（🟢 新增｜📝 `02_04` 設計基準版）
- **操作位置**：醫師將看診中（`IN_CONSULTATION`）病患推進完成看診（支援軟關機後不斷線推進與 `SUSPENDING` 自動收口，`TC-059`）
- **真實入口**：`POST /api/v1/queue/registrations/{registrationId}/complete-consultation`（`modules/registration/controllers/queue_controller.py` → `complete_consultation_use_case.py` → `QueueCommandService` / `FinalizeSuspendingSessionIfDrainedUseCase` / `WriteAuditLogUseCase`）
- **輸入／回傳摘要**：Path `registrationId` → `200 RegistrationItemDto`（轉 `COMPLETED`、永久鎖存 `visitType` 快照並記 `completedAt`）。
- **快取／外部副作用**：單交易更新 `registrations`、檢查並自動收口 `SUSPENDING → SUSPENDED` 釋放診間鎖、寫入 `QUEUE_CONSULTATION_COMPLETED` 安全稽核。

```text
操作位置：醫師將看診中（IN_CONSULTATION）病患推進完成看診（支援軟關機後不斷線推進與 SUSPENDING 自動收口，TC-059）
├─ 🟣 複用｜[Middleware] 取值：讀取或生成請求 Trace ID 並寫入回應 X-Trace-Id [共用: TraceIdMiddleware] [01_01/D-03]
├─ 🟣 複用｜[Middleware] 驗證：CSRF 自訂 Header（X-Requested-With: MedHub，缺漏回 403）[共用: CsrfHeaderMiddleware] [01_02/D-04]
├─ 🟣 複用｜[Guard] 取值驗證：認證與法定醫師權限守門（嚴格鎖定 ENCOUNTER_WRITE；護理師／櫃檯／藥師／平台一律回 403）[共用: require_permissions] [01_02/D-06][02_04/D-07]
└─ 🟢 新增｜[Controller] POST /api/v1/queue/registrations/{registrationId}/complete-consultation [registration]（轉交 CompleteConsultationUseCase）[PRD 02 §4.5]
   ├─ 🟢 新增｜[UseCase] 驗證：防衛性檢查 auth_context.clinic_id 不可為 None（403）；開啟單一 UnitOfWork 交易 [01_03/D-16][01_01/D-12]
   ├─ 🟢 新增｜[UseCase] 呼叫 QueueCommandService.complete_consultation 驗證並鎖存完成快照 [02_04/D-05][02_04/D-07]
   │  ├─ 🟢 新增｜[Service] 取值驗證：FOR UPDATE 鎖定本診所掛號（404）；僅允 status == IN_CONSULTATION（其餘狀態與終態一律拋 400 QUEUE_INVALID_STATE_TRANSITION）[02_04/D-05][02_04/D-07]
   │  └─ 🟢 新增｜[Service] 透過 VisitTypeClassifierPolicy 計算並永久鎖存 visit_type_snapshot，寫入 status = COMPLETED 與 completed_at [02_03/D-05][02_04/D-07]
   ├─ 🟣 複用｜[UseCase] 呼叫 FinalizeSuspendingSessionIfDrainedUseCase 檢查若所屬診次為 SUSPENDING 且剩餘看診中歸零，同交易自動推進 SUSPENDED 釋放診間鎖 [共用: FinalizeSuspendingSessionUseCase] [02_03/D-03][02_04/D-07]
   ├─ 🟣 複用｜[UseCase] 同交易寫入 QUEUE_CONSULTATION_COMPLETED 安全稽核（零臨床明文）[共用: WriteAuditLogUseCase] [01_02/D-16][02_04/D-10]
   └─ 🟢 新增｜[UseCase] 提交交易並回傳 200 RegistrationItemDto（camelCase）[01_01/D-06]
```

### 44｜POST /api/v1/queue/registrations/{registrationId}/skip — 標記過號（🟢 新增｜📝 `02_04` 設計基準版）
- **操作位置**：櫃檯／護理師／醫師將候診中（`CHECKED_IN`）未應叫病人移入過號區（`TC-048`、`TC-049`、`TC-053`）
- **真實入口**：`POST /api/v1/queue/registrations/{registrationId}/skip`（`modules/registration/controllers/queue_controller.py` → `skip_queue_registration_use_case.py` → `QueueCommandService` / `WriteAuditLogUseCase`）
- **輸入／回傳摘要**：Path `registrationId` → `200 RegistrationItemDto`（轉 `SKIPPED`，保留原流水號序）。
- **快取／外部副作用**：單交易更新 `registrations.status = SKIPPED` 並寫入 `QUEUE_SKIPPED` 安全稽核。

```text
操作位置：櫃檯／護理師／醫師將候診中（CHECKED_IN）未應叫病人移入過號區（TC-048、TC-049、TC-053）
├─ 🟣 複用｜[Middleware] 取值：讀取或生成請求 Trace ID 並寫入回應 X-Trace-Id [共用: TraceIdMiddleware] [01_01/D-03]
├─ 🟣 複用｜[Middleware] 驗證：CSRF 自訂 Header（X-Requested-With: MedHub，缺漏回 403）[共用: CsrfHeaderMiddleware] [01_02/D-04]
├─ 🟣 複用｜[Guard] 取值驗證：認證與權限守門（QUEUE_MANAGE；開放櫃檯／護理師／醫師協作，藥師與平台回 403）[共用: require_permissions] [01_02/D-06][02_04/D-06]
└─ 🟢 新增｜[Controller] POST /api/v1/queue/registrations/{registrationId}/skip [registration]（轉交 SkipQueueRegistrationUseCase）[PRD 02 §4.4]
   ├─ 🟢 新增｜[UseCase] 驗證：防衛性檢查 auth_context.clinic_id 不可為 None（403）；開啟單一 UnitOfWork 交易 [01_03/D-16][01_01/D-12]
   ├─ 🟢 新增｜[UseCase] 呼叫 QueueCommandService.skip 驗證狀態並轉 SKIPPED [02_04/D-05][02_04/D-06]
   │  ├─ 🟢 新增｜[Service] 取值驗證：FOR UPDATE 鎖定本診所掛號（404）；僅允 status == CHECKED_IN（其餘狀態與終態一律拋 400 QUEUE_INVALID_STATE_TRANSITION，TC-053）[02_04/D-05][02_04/D-06]
   │  └─ 🟢 新增｜[Service] 更新 status = SKIPPED（保留原 sequence_no 號序與掛號明細，移入過號區）[02_04/D-06]
   ├─ 🟣 複用｜[UseCase] 同交易寫入 QUEUE_SKIPPED 安全稽核（零臨床明文）[共用: WriteAuditLogUseCase] [01_02/D-16][02_04/D-10]
   └─ 🟢 新增｜[UseCase] 提交交易並回傳 200 RegistrationItemDto（camelCase）[01_01/D-06]
```

### 45｜POST /api/v1/queue/registrations/{registrationId}/recall — 過號拉回候診並自由指定插入順位（🟢 新增｜📝 `02_04` 設計基準版）
- **操作位置**：櫃檯／護理師／醫師將過號（`SKIPPED`）病人拉回候診清單並精準插入任意順位（`TC-048`、`TC-049`、`TC-053`）
- **真實入口**：`POST /api/v1/queue/registrations/{registrationId}/recall`（`modules/registration/controllers/queue_controller.py` → `recall_queue_registration_use_case.py` → `LockAndAllocateSessionSequenceUseCase` / `QueueCommandService` / `WriteAuditLogUseCase`）
- **輸入／回傳摘要**：Path `registrationId` ＋ `RecallQueueRegistrationRequestDto`（選填 `beforeRegistrationId?`、`afterRegistrationId?`、`position?: "HEAD" | "TAIL"`）→ `200 RegistrationItemDto`（轉 `CHECKED_IN` 與新 `queueRank`）。
- **快取／外部副作用**：單交易鎖定所屬診次行序列化順位計算，更新 `registrations`（間距不足自動單診次重編 `1000, 2000…`）並寫入 `QUEUE_RECALLED` 安全稽核。

```text
操作位置：櫃檯／護理師／醫師將過號（SKIPPED）病人拉回候診清單並精準插入任意順位（TC-048、TC-049、TC-053）
├─ 🟣 複用｜[Middleware] 取值：讀取或生成請求 Trace ID 並寫入回應 X-Trace-Id [共用: TraceIdMiddleware] [01_01/D-03]
├─ 🟣 複用｜[Middleware] 驗證：CSRF 自訂 Header（X-Requested-With: MedHub，缺漏回 403）[共用: CsrfHeaderMiddleware] [01_02/D-04]
├─ 🟣 複用｜[Guard] 取值驗證：認證與權限守門（QUEUE_MANAGE；藥師與平台回 403）[共用: require_permissions] [01_02/D-06][02_04/D-06]
└─ 🟢 新增｜[Controller] POST /api/v1/queue/registrations/{registrationId}/recall [registration]（轉交 RecallQueueRegistrationUseCase）[PRD 02 §4.4]
   ├─ 🟢 新增｜[UseCase] 驗證：防衛性檢查 auth_context.clinic_id 不可為 None（403）；預檢定位參數互斥（beforeRegistrationId / afterRegistrationId / position 最多擇一，衝突拋 400 QUEUE_REORDER_TARGET_INVALID；皆未傳預設 TAIL）[01_03/D-16][02_04/D-06]
   ├─ 🟣 複用｜[UseCase] 開啟單一 UnitOfWork 交易，預讀原掛號取得 session_id（404），透過 LockAndAllocateSessionSequenceUseCase.lock_sessions_ordered 鎖定該診次行序列化同診次排序 [共用: LockAndAllocateSessionSequenceUseCase] [01_01/D-12][02_03/D-01][02_04/D-06]
   ├─ 🟢 新增｜[UseCase] 呼叫 QueueCommandService.recall 檢核狀態、計算新 queue_rank 並轉回 CHECKED_IN [02_04/D-04][02_04/D-05][02_04/D-06]
   │  ├─ 🟢 新增｜[Service] 取值驗證：FOR UPDATE 鎖定目標掛號並驗 status == SKIPPED（終態與其他狀態拋 400 QUEUE_INVALID_STATE_TRANSITION，TC-053）；驗診次為 OPEN 或 CLOSED_FOR_NEW（SUSPENDED / SUSPENDING 拋 400 QUEUE_SESSION_NOT_AVAILABLE）[02_04/D-04][02_04/D-05][02_04/D-06]
   │  ├─ 🟢 新增｜[Service] 取值驗證：查詢同診次所有 CHECKED_IN 掛號（依 queue_rank ASC, sequence_no ASC），驗證參照目標存在且為同診次 CHECKED_IN（不符拋 400 QUEUE_REORDER_TARGET_INVALID）[02_04/D-06]
   │  └─ 🟢 新增｜[Service] 寫入 status = CHECKED_IN 與新 queue_rank（中點間距法 (prev + next) // 2；若相鄰差 <= 1 自動於同交易將全診次 CHECKED_IN 重編為 1000, 2000, 3000…，TC-049）[02_04/D-06]
   ├─ 🟣 複用｜[UseCase] 同交易寫入 QUEUE_RECALLED 安全稽核（含目標順位與定位方式，零臨床明文）[共用: WriteAuditLogUseCase] [01_02/D-16][02_04/D-10]
   └─ 🟢 新增｜[UseCase] 提交交易並回傳 200 RegistrationItemDto（camelCase）[01_01/D-06]
```

### 46｜POST /api/v1/queue/registrations/{registrationId}/reorder — 候診中隨時自由插隊調序（🟢 新增｜📝 `02_04` 設計基準版）
- **操作位置**：櫃檯／護理師／醫師將未過號之候診中（`CHECKED_IN`）病人自由插隊調整順序（`TC-048`、`TC-050`、`TC-053`）
- **真實入口**：`POST /api/v1/queue/registrations/{registrationId}/reorder`（`modules/registration/controllers/queue_controller.py` → `reorder_queue_registration_use_case.py` → `LockAndAllocateSessionSequenceUseCase` / `QueueCommandService` / `WriteAuditLogUseCase`）
- **輸入／回傳摘要**：Path `registrationId` ＋ `ReorderQueueRegistrationRequestDto`（`beforeRegistrationId?`、`afterRegistrationId?`、`position?: "HEAD" | "TAIL"`，必擇一且不指自己）→ `200 RegistrationItemDto`。
- **快取／外部副作用**：單交易鎖定診次行，以中點間距法更新 `queue_rank`（間距不足自動單診次重編）並寫入 `QUEUE_REORDERED` 安全稽核。

```text
操作位置：櫃檯／護理師／醫師將未過號之候診中（CHECKED_IN）病人自由插隊調整順序（TC-048、TC-050、TC-053）
├─ 🟣 複用｜[Middleware] 取值：讀取或生成請求 Trace ID 並寫入回應 X-Trace-Id [共用: TraceIdMiddleware] [01_01/D-03]
├─ 🟣 複用｜[Middleware] 驗證：CSRF 自訂 Header（X-Requested-With: MedHub，缺漏回 403）[共用: CsrfHeaderMiddleware] [01_02/D-04]
├─ 🟣 複用｜[Guard] 取值驗證：認證與權限守門（QUEUE_MANAGE；藥師與平台回 403）[共用: require_permissions] [01_02/D-06][02_04/D-06]
└─ 🟢 新增｜[Controller] POST /api/v1/queue/registrations/{registrationId}/reorder [registration]（轉交 ReorderQueueRegistrationUseCase）[PRD 02 §4.4]
   ├─ 🟢 新增｜[UseCase] 驗證：防衛性檢查 auth_context.clinic_id 不可為 None（403）；預檢定位參數必擇一且不可指向自己（缺漏／衝突／指向自己拋 400 QUEUE_REORDER_TARGET_INVALID）[01_03/D-16][02_04/D-06]
   ├─ 🟣 複用｜[UseCase] 開啟單一 UnitOfWork 交易，預讀原掛號取得 session_id（404），鎖定該診次行序列化同診次排序 [共用: LockAndAllocateSessionSequenceUseCase] [01_01/D-12][02_03/D-01][02_04/D-06]
   ├─ 🟢 新增｜[UseCase] 呼叫 QueueCommandService.reorder 驗證並重算 queue_rank [02_04/D-05][02_04/D-06]
   │  ├─ 🟢 新增｜[Service] 取值驗證：FOR UPDATE 鎖定目標掛號並驗 status == CHECKED_IN（終態與其他狀態拋 400 QUEUE_INVALID_STATE_TRANSITION）；驗診次為 OPEN 或 CLOSED_FOR_NEW（400 QUEUE_SESSION_NOT_AVAILABLE）[02_04/D-04][02_04/D-05][02_04/D-06]
   │  └─ 🟢 新增｜[Service] 以中點間距法與自動重編邏輯，將目標掛號移至指定順位並更新 queue_rank（TC-050）[02_04/D-06]
   ├─ 🟣 複用｜[UseCase] 同交易寫入 QUEUE_REORDERED 安全稽核（零臨床明文）[共用: WriteAuditLogUseCase] [01_02/D-16][02_04/D-10]
   └─ 🟢 新增｜[UseCase] 提交交易並回傳 200 RegistrationItemDto（camelCase）[01_01/D-06]
```

### 47｜POST /api/v1/schedule/sessions/{sessionId}/close — 結束診次（Server 軟關機 `CLOSED_FOR_NEW`）（🟢 新增｜📝 `02_04` 設計基準版）
- **操作位置**：負責人／管理員／櫃檯（全院）或當班醫師（僅自己診次）於 `/queue` 按「結束診次（軟關機）」並確認（`TC-054`～`TC-056`、`TC-058`、`TC-059`、`TC-063`）
- **真實入口**：`POST /api/v1/schedule/sessions/{sessionId}/close`（`modules/schedule/controllers/schedule_controller.py` → `close_session_use_case.py` → `ScheduleCommandService` / `SessionCloseScopePolicy` / `SessionRegistrationLifecyclePort` / `WriteAuditLogUseCase`）
- **輸入／回傳摘要**：Path `sessionId` ＋ `CloseSessionRequestDto`（`markCheckedInAsNoShow: bool = false`、`reason?`）→ `200 CloseSessionResponseDto`（`item`、`noShowCount`、`retainedCheckedInCount`、`retainedInConsultationCount`）。
- **快取／外部副作用**：單交易更新 `clinic_sessions.status = CLOSED_FOR_NEW`（切斷新掛號、續保實體診間鎖、不影響他診間），透過 Port 將 `BOOKED`/`SKIPPED`（及可選 `CHECKED_IN`）轉 `NO_SHOW`（號序永不回填）、100% 保留 `IN_CONSULTATION` 與預設保留 `CHECKED_IN`，寫入 `SCHEDULE_SESSION_CLOSED` 稽核。

```text
操作位置：負責人／管理員／櫃檯（全院）或當班醫師（僅自己診次）於 /queue 按「結束診次（軟關機）」並確認（TC-054～056、TC-058、TC-059、TC-063）
├─ 🟣 複用｜[Middleware] 取值：讀取或生成請求 Trace ID 並寫入回應 X-Trace-Id [共用: TraceIdMiddleware] [01_01/D-03]
├─ 🟣 複用｜[Middleware] 驗證：CSRF 自訂 Header（X-Requested-With: MedHub，缺漏回 403）[共用: CsrfHeaderMiddleware] [01_02/D-04]
├─ 🟣 複用｜[Guard] 取值驗證：認證與權限守門（REGISTRATION_MANAGE；純護理師與藥師回 403；負責人 GRANT: REGISTRATION_MANAGE 之護理師 0 秒通過 TC-063）[共用: require_permissions] [01_02/D-06][02_04/D-08]
└─ 🟢 新增｜[Controller] POST /api/v1/schedule/sessions/{sessionId}/close [schedule]（轉交 CloseSessionUseCase）[PRD 02 §4.5]
   ├─ 🟢 新增｜[UseCase] 驗證：防衛性檢查 auth_context.clinic_id 不可為 None（403）；開啟單一 UnitOfWork 交易 [01_03/D-16][01_01/D-12]
   ├─ 🟢 新增｜[UseCase] 呼叫 ScheduleCommandService 鎖定診次、驗權限範圍與 OPEN 狀態並推進 CLOSED_FOR_NEW [02_04/D-08]
   │  ├─ 🟢 新增｜[Service] 取值驗證：FOR UPDATE 鎖定本診所目標診次（404）並留 before_data；交由 SessionCloseScopePolicy 檢核範圍（純 DOCTOR 角色限關自己當班 practitioner_id == user_id，關他診拋 403 SCHEDULE_SESSION_CLOSE_FORBIDDEN_OTHER_PRACTITIONER，TC-056）[02_04/D-08]
   │  ├─ 🟢 新增｜[Service] 驗證：診次必為 OPEN（CLOSED_FOR_NEW 回 409 SCHEDULE_SESSION_CLOSED；SUSPENDED 回 409 SCHEDULE_SESSION_SUSPENDED；SUSPENDING 回 409 SCHEDULE_SESSION_SUSPENDING）[02_02/D-07][02_03/D-03][02_04/D-08]
   │  └─ 🟢 新增｜[Service] 寫入 status = CLOSED_FOR_NEW（切斷新掛號、續保實體診間 PG16 排他鎖、多診間 100% 獨立互不干擾 TC-055）[02_04/D-08]
   ├─ 🟣 複用｜[UseCase] 透過 Port 同交易委由 registration 執行軟關機處置 [共用: SessionRegistrationLifecyclePort] [02_03/D-01][02_04/D-08]
   │  └─ 🟢 新增｜apply_session_close_disposition：將 BOOKED / SKIPPED（及若 markCheckedInAsNoShow=true 含 CHECKED_IN）批次轉 NO_SHOW 並記 no_show_at（號序永不回填 TC-058）；100% 保留 IN_CONSULTATION 與預設保留 CHECKED_IN 繼續看完（TC-054、TC-059）[02_04/D-08]
   ├─ 🟣 複用｜[UseCase] 同交易寫入 SCHEDULE_SESSION_CLOSED 安全稽核（含 noShowCount、retainedCheckedInCount、retainedInConsultationCount、markCheckedInAsNoShow 與 reason）[共用: WriteAuditLogUseCase] [01_02/D-16][02_04/D-08][02_04/D-10]
   └─ 🟢 新增｜[UseCase] 提交交易並回傳 200 CloseSessionResponseDto（camelCase）[01_01/D-06][02_04/D-08]
```

### 48｜POST /api/v1/schedule/sessions/sweep-overdue — 跨日未結束診次清場端點（🟢 新增｜📝 `02_04` 設計基準版）
- **操作位置**：診所負責人／管理員異常手動補跑跨日清場，或提測環境驗證跨日清場邏輯（`TC-057`；與 CLI／`lifespan` 背景排程共用核心 UseCase）
- **真實入口**：`POST /api/v1/schedule/sessions/sweep-overdue`（`modules/schedule/controllers/schedule_controller.py` → `sweep_overdue_sessions_use_case.py` → `ScheduleCommandService` / `SessionRegistrationLifecyclePort` / `WriteAuditLogUseCase`）
- **輸入／回傳摘要**：`SweepOverdueSessionsRequestDto`（選填 `cutoffDate?`，`APP_ENV=production` 一律鎖死台北今日）→ `200 SweepOverdueSessionsResponseDto`（`cutoffDate`、`closedSessionCount`、`noShowRegistrationCount`、`preservedInConsultationCount`）。
- **快取／外部副作用**：完全冪等；將過期仍 `OPEN` 診次轉 `CLOSED_FOR_NEW`、未進診殘留轉 `NO_SHOW`，嚴格保護 `IN_CONSULTATION` 與 `SUSPENDED_PENDING_RESCHEDULE` 不動，有異動寫 `SCHEDULE_OVERDUE_SWEPT` 稽核。

```text
操作位置：診所負責人／管理員異常手動補跑跨日清場，或提測環境驗證跨日清場邏輯（TC-057；與 CLI／lifespan 背景排程共用核心 UseCase）
├─ 🟣 複用｜[Middleware] 取值：讀取或生成請求 Trace ID 並寫入回應 X-Trace-Id [共用: TraceIdMiddleware] [01_01/D-03]
├─ 🟣 複用｜[Middleware] 驗證：CSRF 自訂 Header（X-Requested-With: MedHub，缺漏回 403）[共用: CsrfHeaderMiddleware] [01_02/D-04]
├─ 🟣 複用｜[Guard] 取值驗證：認證與排班管理權限守門（CLINIC_SCHEDULE_MANAGE；僅負責人與管理員，其餘與平台回 403）[共用: require_permissions] [01_02/D-06][02_04/D-09]
└─ 🟢 新增｜[Controller] POST /api/v1/schedule/sessions/sweep-overdue [schedule]（轉交 SweepOverdueSessionsUseCase）[PRD 02 §4.5]
   ├─ 🟢 新增｜[UseCase] 驗證：防衛性檢查 auth_context.clinic_id 不可為 None（403）；解析 cutoffDate（APP_ENV=production 一律忽略自訂值強制鎖死台北今日；dev/test 未傳預設台北今日）[01_03/D-16][02_04/D-09]
   ├─ 🟢 新增｜[UseCase] 開啟單一 UnitOfWork 交易，呼叫 ScheduleCommandService 鎖定並將 session_date < cutoffDate 且仍 OPEN 之過期診次推進為 CLOSED_FOR_NEW [01_01/D-12][02_04/D-09]
   ├─ 🟣 複用｜[UseCase] 透過 Port 同交易委由 registration 執行跨日殘留結清 [共用: SessionRegistrationLifecyclePort] [02_03/D-01][02_04/D-09]
   │  └─ 🟢 新增｜sweep_overdue_registrations：將 session_date < cutoffDate 之未進診間殘留（BOOKED / CHECKED_IN / SKIPPED）批次轉 NO_SHOW（記 no_show_at、號序不回填）；嚴格保護 IN_CONSULTATION（看診中草稿，E12 TC-057）與 SUSPENDED_PENDING_RESCHEDULE（待改約名單）原封不動 [02_04/D-09]
   ├─ 🟣 複用｜[UseCase] 若有異動則同交易寫入 SCHEDULE_OVERDUE_SWEPT 安全稽核（含 cutoffDate、closedSessionCount、noShowRegistrationCount、preservedInConsultationCount）[共用: WriteAuditLogUseCase] [01_02/D-16][02_04/D-09][02_04/D-10]
   └─ 🟢 新增｜[UseCase] 提交交易並回傳 200 SweepOverdueSessionsResponseDto（完全冪等，camelCase）[01_01/D-06][02_04/D-09]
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

### [共用: PatientQueryService] 病人防窺行政摘要唯讀查詢（`apps/api/src/medhub_api/modules/patient/services/queries/patient_query_service.py`）
```text
└─ 🟢 新增｜[Service] 取值驗證：供掛號／候診跨 Boundary 單筆或批次查詢本診所病人行政摘要（查無拋 404），僅暴露防窺布林 hasClinicalAlert、絕不回傳過敏原或重大註記明文 [02_01/D-01][02_01/D-06][02_03/D-10]
```

### [共用: ScheduleQueryService] 排班診次快照唯讀查詢（`apps/api/src/medhub_api/modules/schedule/services/queries/schedule_query_service.py`）
```text
└─ 🟢 新增｜[Service] 取值：零跨模組依賴，供排班／掛號／候診依日期區間或批次 session_ids 唯讀取得 clinic_sessions 歷史快照與當班主診資訊 [02_02/D-01][02_02/D-02][02_03/D-01]
```

### [共用: SessionRegistrationLifecyclePort] 排班停診／代診／軟關機／清場反向掛號連動依賴反轉介面（`modules/schedule/ports/session_registration_lifecycle_port.py` ← `modules/registration/ports/registration_session_lifecycle_adapter.py`）
```text
├─ 🟢 新增｜[Port] 啟動注入：main.py 將 RegistrationSessionLifecyclePortAdapter 注入 app.state（缺省回退 NoOp，維持 schedule 零匯入 registration）[02_03/D-01]
├─ 🟢 新增｜[Adapter] 取值：get_session_registration_counts 於呼叫端同交易 session 統計該診次 IN_CONSULTATION / 未進診間 / COMPLETED 筆數 [02_03/D-01][02_03/D-02][02_03/D-03]
├─ 🟢 新增｜[Adapter] apply_session_suspension_disposition 於呼叫端同交易 session 呼 SuspendSessionRegistrationsUseCase 執行 SessionSuspensionDispositionPolicy（將未進診間者批次轉 SUSPENDED_PENDING_RESCHEDULE）[02_03/D-01][02_03/D-04]
├─ 🟢 新增｜[Adapter] apply_session_close_disposition 於呼叫端同交易 session 呼 CloseSessionRegistrationsUseCase 將 BOOKED/SKIPPED（及選配 CHECKED_IN）批次轉 NO_SHOW，100% 保留 IN_CONSULTATION 與預設保留 CHECKED_IN [02_04/D-08]
└─ 🟢 新增｜[Adapter] sweep_overdue_registrations 於呼叫端同交易 session 呼 SweepOverdueRegistrationsUseCase 將過期診次未進診殘留轉 NO_SHOW，嚴格保護 IN_CONSULTATION 與 SUSPENDED_PENDING_RESCHEDULE [02_04/D-09]
```

### [共用: LockAndAllocateSessionSequenceUseCase] 跨 Boundary 診次升冪行鎖與原子發號（`apps/api/src/medhub_api/modules/schedule/use_cases/commands/lock_and_allocate_session_sequence_use_case.py`）
```text
├─ 🟢 新增｜[UseCase] lock_sessions_ordered：於呼叫端現行交易內以固定 UUID 升冪順序（ORDER BY id ASC FOR UPDATE）一次鎖定單筆或雙診次 clinic_sessions 行，跨診所或任一查無拋 404，徹底杜絕交叉改掛死鎖 [02_03/D-01][02_03/D-07]
└─ 🟢 新增｜[UseCase] allocate_next_sequence：由外部模組 [UseCase] 層於驗證全過後呼叫，將已鎖定診次之 next_sequence_no 原子遞增 +1 並回傳新號序（嚴守 import-linter 跨模組寫入不越層，單調遞增永不回填，TC-042）[02_03/D-01][02_03/D-07]
```

### [共用: FinalizeSuspendingSessionUseCase] 停診收尾看診中歸零自動收口（`apps/api/src/medhub_api/modules/schedule/use_cases/commands/finalize_suspending_session_use_case.py` ← `modules/registration/use_cases/commands/finalize_suspending_session_if_drained_use_case.py`）
```text
├─ 🟢 新增｜[UseCase] 於現行或獨立交易內 FOR UPDATE 鎖定指定 clinic_sessions 行；若狀態非 SUSPENDING 則冪等返回 False [02_03/D-03]
├─ 🟢 新增｜[UseCase] 透過 SessionRegistrationLifecyclePort 查詢該診次剩餘 IN_CONSULTATION 筆數；若 > 0 維持 SUSPENDING 返回 False [02_03/D-01][02_03/D-03]
└─ 🟢 新增｜[UseCase] 當 IN_CONSULTATION == 0 時將診次自 SUSPENDING 正式推進 SUSPENDED（同步釋放 PG16 Partial EXCLUDE 診間排他鎖），並同交易寫入 SCHEDULE_SESSION_SUSPENDED 稽核（metadata.finalizedFromSuspending=true）供未來 02_04/PRD 03 結案流自動觸發 [02_03/D-03]
```

### [共用: ClinicQueryService] 診所高權限政策快照唯讀查詢（`apps/api/src/medhub_api/modules/clinic/services/queries/clinic_query_service.py`）
```text
└─ ⚪ 沿用｜[Service] 取值：get_policy_snapshot 唯讀回傳診所 outpatient_workflow_mode（報到分離／忽略報到）與 allow_doctor_edit_vital_signs（醫師覆寫開關），供 vitals 與 queue 即時 0 秒套用 [02_01/D-09][02_04/D-02][02_04/D-04]
```

### [共用: RegistrationQueryService] 掛號歸屬與狀態唯讀查詢（`apps/api/src/medhub_api/modules/registration/services/queries/registration_query_service.py`）
```text
└─ 🟢 新增｜[Service] 取值驗證：供 vitals 等下游臨床模組跨 Boundary 唯讀驗證掛號歸屬本診所（跨診所或查無拋 404），回傳 patient_id 與目前 status 供終態檢核，維持零循環 DAG [02_03/D-01][02_04/D-01]
```

### [共用: WriteAuditLogUseCase] 不可竄改安全稽核寫入（`apps/api/src/medhub_api/modules/audit/use_cases/commands/write_audit_log_use_case.py`）
```text
├─ 🟢 新增｜[Enum] AuditEventType 新增 PATIENT_*（4 項，02_01）、SCHEDULE_*（12 項，02_02 ＋ 2 項 CLOSED/OVERDUE_SWEPT，02_04）、REGISTRATION_*（3 項，02_03）、VITAL_SIGN_*（2 項，02_04）與 QUEUE_*（6 項，02_04）（`modules/audit/enums/audit_event_type.py`）[02_01/D-01][02_01/D-06][02_02/D-08][02_03/D-10][02_04/D-10]
└─ ⚪ 沿用｜[UseCase] 於呼叫端同一 UnitOfWork 交易內寫入不可竄改 audit_logs（臨床背景、過敏與生命徵象事件僅收隱私安全摘要零明文，排班、掛號與候診營運事件供負責人與管理員查閱）[01_02/D-16][02_01/D-06][02_02/D-08][02_03/D-10][02_04/D-10]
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

### Migration `0006_clinic_registrations`（檔名 `apps/api/alembic/versions/0006_clinic_registrations.py`，`02_03`，✅ 實作核實版）

```text
Migration 0006_clinic_registrations（down_revision = 0005_clinic_schedule_management，revision 長度 25 字元 <= VARCHAR(32)）
├─ 🟡 修改｜表 `clinic_sessions`：重建約束 `ck_clinic_sessions_status_valid` 納入 `SUSPENDING`（OPEN/SUSPENDING/CLOSED_FOR_NEW/SUSPENDED）；既有 PG16 Partial Exclusion `ex_clinic_sessions_room_time_no_overlap`（WHERE status <> 'SUSPENDED'）自然持續於 SUSPENDING 期間鎖住實體診間防撞房，收口轉 SUSPENDED 後自動釋放 [02_03/D-03]
├─ 🟢 新增｜獨立 Boundary `modules/registration/` 四層結構＋四大策略層（含繁中 AI 導讀架構註解），並於 `pyproject.toml` 補齊 `import-linter` 硬契約鎖死 `schedule`、`platform`、`auth.guards` 嚴禁依賴 `registration`（零循環 DAG）[02_03/D-01][02_03/D-03][02_03/D-04][02_03/D-05]
├─ 🟢 新增｜表 `registrations`（一次鋪齊 `02_03`＋`02_04` 8 態、`queue_rank = seq * 1000`、`actual_practitioner_*` 未進診前為 NULL、`visit_type_snapshot` 結案鎖存、`coverage_type` 預設 SELF_PAY、`external_source_*` 預留與完整時間戳）[02_03/D-02][02_03/D-05][02_03/D-09]
│  ├─ 🟢 新增｜CHECK 約束：`sequence_no >= 1`、`queue_rank >= 1`、`registration_type` 2 態、`status` 8 態、`registration_type = 'APPOINTMENT' OR appointment_time IS NULL`、`visit_type_snapshot` 合法值 [02_03/D-02][02_03/D-05][02_03/D-11]
│  ├─ 🟢 新增｜Partial Unique Index `uq_registrations_active_patient_per_session(clinic_id, session_id, patient_id) WHERE status NOT IN ('CANCELLED', 'NO_SHOW')`（DB 級守死同病人同診次防重掛 E4 TC-036）[02_03/D-08]
│  ├─ 🟢 新增｜Unique Index `uq_registrations_clinic_session_seq(clinic_id, session_id, sequence_no)`（同診次流水號序絕對唯一，單調遞增永不回填 E10 TC-042）[02_03/D-07]
│  └─ 🟢 新增｜查詢與同步索引：`ix_registrations_clinic_session_status_rank`、`ix_registrations_clinic_patient_status`、`ix_registrations_clinic_status_created`、`ix_registrations_clinic_updated`（加速候診排序、初／複診判定、停診待改約清單與 PRD 06 游標同步）[02_03/D-02][02_03/D-05][02_03/D-11]
└─ 🟢 新增｜表 `registration_reschedule_logs`（改掛留痕軌跡：前後診次 ID／號序／狀態／診次文字快照、`is_overbooked`、選填 `reason` 與操作者快照；含索引 `ix_reg_reschedule_logs_clinic_reg_created`）[02_03/D-06]
```

### Migration `0007_visit_vital_signs`（檔名 `apps/api/alembic/versions/0007_visit_vital_signs.py`，`02_04`，📝 設計基準版）

```text
Migration 0007_visit_vital_signs（down_revision = 0006_clinic_registrations，revision 長度 22 字元 <= VARCHAR(32)）
├─ 🟢 新增｜獨立臨床 Boundary `modules/vitals/` 四層結構，並於 `pyproject.toml` 補齊 5 條 `import-linter` 硬契約（累計 43/43 KEPT），鎖死 `registration`/`schedule`/`patient`/`platform`/`auth.guards` 嚴禁依賴 `vitals`（零循環 DAG）[02_04/D-01]
└─ 🟢 新增｜表 `visit_vital_signs`（單次就診生命徵象累加快照列；8 項強型別 nullable 數值欄對齊 TW Core IG v1.0.0 LOINC/UCUM ＋ `extra_measurements` JSONB ＋ `note` 可空 ＋ `recorded_by_*` / `updated_by_*` ＋ `external_source_*`）[02_04/D-01][02_04/D-02]
   ├─ 🟢 新增｜CHECK 約束：8 項生理合理硬界、`ck_visit_vital_signs_bp_pair`（血壓成對且收縮壓 > 舒張壓）、`ck_visit_vital_signs_updated_audit`（修改人 ID 與姓名快照成對一致）[02_04/D-01][02_04/D-02]
   └─ 🟢 新增｜索引：`ix_visit_vital_signs_clinic_reg_measured`（當次時間軸）、`ix_visit_vital_signs_clinic_patient_measured`（PRD 03 歷史時間軸）、`ix_visit_vital_signs_clinic_updated`（PRD 06 游標同步）[02_04/D-01]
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

- **`02_03`**：
  - **內圈工程閉環**：`3/8` 次通過（修正 `ruff format`、整合測試與單元測試型別標註、前端 React Fast Refresh 抽取 `registration-status.ts` 與元件 `variant` 型別；收尾微調 `SessionsTab.tsx` 合併代診連動筆數與跨診間提醒後再次重跑 `make check` 全過）。
    - `make check-contracts`：OpenAPI JSON 與自動生成 TS 型別 0 漂移。
    - `make api-check`：`ruff check` 0 誤、`ruff format --check`（354 檔通過）、`pyright`（strict，0 errors / 0 warnings）、`lint-imports`（**38 kept / 0 broken**，含 `registration` 四層契約與 `schedule`／`platform`／`auth.guards` 禁依賴 `registration` 零循環 DAG 鐵律）、`pytest`（**52/52 passed**）。
    - `make web-check`：`eslint` 0 誤（0 warnings）、`prettier --check` 全數通過、`tsc --noEmit` 0 誤、`vitest run`（**12 檔 21/21 passed**）、`vite build` 成功。
  - **真實資料庫整合驗證**：於 `deploy/docker-compose.test.yml`（真實 PostgreSQL 16 ＋ Redis 7）完整驗證 Migration `0006_clinic_registrations` 雙向升降版（`alembic upgrade head` → `alembic downgrade -1` → `alembic upgrade head` 全過，實證 `op.f("ck_clinic_sessions_status_valid")` 納入／還原 `SUSPENDING`、Partial Unique Index 與 `registrations`/`registration_reschedule_logs` 建撤表），並執行 `MEDHUB_TEST_DATABASE_URL=... MEDHUB_TEST_REDIS_URL=... uv run pytest -v tests/integration/test_schedule_management_e2e.py tests/integration/test_registration_management_e2e.py` → **8/8 passed**（實證 PG16 `SELECT ... ORDER BY id ASC FOR UPDATE` 併發 A→B／B→A 交叉改掛零死鎖、目標滿額原子回滾保原單、優雅停診 `SUSPENDING → SUSPENDED` 看診中歸零自動收口與釋放診間鎖、同診次重掛 DB 級 409 與跨診所／RBAC 隔離）。
  - **外圈真實瀏覽器全量自測**：`3/5` 輪全數通過（第 1 輪將 `02_03` 測試診次改開於專屬 `0203專診A/B` 避免與 `02_02` 週表套用撞診間；第 2 輪改用 `PatientQuickSearchBar` 精準選取既有種子病人、修正 `SessionsTab.tsx` 同時顯示代診連動筆數與跨診間提醒不被覆蓋；第 3 輪重建乾淨容器後執行全量 `pnpm --dir apps/web test:e2e` → **31/31 passed（1.2m）**，零截圖殘留，並已執行 `docker compose -f deploy/docker-compose.test.yml down -v` 與清除 `test-results/`）。
    - `測試案例.md`：累計 **37/37 條 TC（`02_01` 18 條 ＋ `02_02` 7 條 ＋ `02_03` 12 條：`TC-017`、`TC-030`、`TC-031`、`TC-035`～`TC-042`、`TC-044`）100% `✅ 通過`**；`⚠️ 特殊備註略過` 0 條；其餘 27 條（`02_04`）標記 `⏭️ 待後續包`。
  - **新增／更新測試清單**：
    - 後端單元：`apps/api/tests/unit/test_registration_rules.py`（新增，5 項測試驗證四大策略邊界與號序／狀態機規則）、`apps/api/tests/unit/test_seed_dev_guardrails.py`（更新驗證 4 場示範診次與 5 筆涵蓋 `COMPLETED`/`BOOKED`/`IN_CONSULTATION` 掛號種子及冪等性）
    - 後端整合：`apps/api/tests/integration/test_registration_management_e2e.py`（新增，4 項全生命週期／優雅停診自動收口／併發交叉改掛零死鎖與回滾／RBAC 與防窺稽核測試）、`apps/api/tests/integration/test_schedule_management_e2e.py`（更新配合 `SuspendSessionResponseDto`）、`apps/api/tests/integration/auth_test_harness.py`（擴充 `registration` InMemory 倉儲與真實 DB `TRUNCATE`）
    - 前端單元：`apps/web/src/features/registrations/pages/RegistrationsPage.test.tsx`（新增，2 項測試驗證雙軌切換、額滿 409 加號確認、防窺列表顯隱與側邊抽屜）、`apps/web/src/locales/locales.test.ts`（更新涵蓋 9 組語系檔含 `registrations.json`）
    - 真實瀏覽器 E2E：`tests/e2e/prd02/02_03_registration_management.spec.ts`（新增，5 項連續整合場景完整覆蓋全部 12 條 `02_03` TC、優雅停診 `SUSPENDING` 二次確認與 `/registrations?tab=pending-reschedule` 一鍵跳轉、側邊抽屜臨床背景顯隱隔離與 `/audit-logs` 零明文稽核驗證）



