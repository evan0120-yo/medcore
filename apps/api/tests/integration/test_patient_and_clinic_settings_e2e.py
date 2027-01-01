import asyncio

from httpx import ASGITransport, AsyncClient

from medhub_api.common.enums.clinic_role import ClinicRole
from tests.integration.auth_test_harness import (
    CSRF_HEADERS,
    AuthIntegrationHarness,
    create_auth_integration_harness,
)


async def _login_client(
    harness: AuthIntegrationHarness,
    email: str,
    password: str,
    *,
    is_platform: bool = False,
) -> AsyncClient:
    client = AsyncClient(transport=ASGITransport(app=harness.app), base_url="http://testserver")
    endpoint = "/api/v1/platform/auth/login" if is_platform else "/api/v1/auth/login/password"
    resp = await client.post(
        endpoint,
        json={"email": email, "password": password},
        headers=CSRF_HEADERS,
    )
    assert resp.status_code == 200, resp.text
    return client


# 測試原因／保護點：驗證 PRD 02 擴充之 PATIENT 10 欄規則、核心 3 欄鎖定（TC-001）、TC-002 儲存與稽核、TC-003 門診狀態機模式與 TC-004 Vital Signs 醫師覆寫政策開關，以及 TC-006 管理員／櫃檯越權回 403 與 TC-007 隱藏＋必填回 400。
# 開發文件出處：docs/prd/phase1_單一診所上線/done/02_掛號與候診/dev/pending/01_後台政策欄位擴充與病人臨床主檔/開發文件.md §API #1～#4、§測試與驗收條件 #3
async def test_clinic_patient_field_settings_and_outpatient_policies_e2e() -> None:
    harness = await create_auth_integration_harness()
    try:
        await harness.create_clinic_staff(
            email="owner@clinic.tw",
            display_name="王院長",
            roles=[ClinicRole.CLINIC_OWNER],
            password="OwnerPassword123!",
        )
        await harness.create_clinic_staff(
            email="admin@clinic.tw",
            display_name="林主管",
            roles=[ClinicRole.ADMIN],
            password="AdminPassword123!",
        )
        await harness.create_clinic_staff(
            email="reception@clinic.tw",
            display_name="吳櫃檯",
            roles=[ClinicRole.RECEPTIONIST],
            password="ReceptionPassword123!",
        )

        owner = await _login_client(harness, "owner@clinic.tw", "OwnerPassword123!")
        admin = await _login_client(harness, "admin@clinic.tw", "AdminPassword123!")
        reception = await _login_client(harness, "reception@clinic.tw", "ReceptionPassword123!")
        try:
            # 1. TC-001：GET /field-settings 回傳 lockedPatientFields 3 欄與 patientFields 10 欄（phone/address 預設必填）
            fields_resp = await owner.get("/api/v1/clinic/field-settings")
            assert fields_resp.status_code == 200
            fields_body = fields_resp.json()
            assert fields_body["lockedPatientFields"] == ["name", "gender", "birthDate"]
            assert len(fields_body["patientFields"]) == 10
            patient_map = {item["fieldKey"]: item for item in fields_body["patientFields"]}
            assert patient_map["phone"]["isRequired"] is True
            assert patient_map["address"]["isRequired"] is True
            assert patient_map["notes"]["isRequired"] is False

            # 2. 櫃檯人員具 PATIENT_READ 亦可唯讀 GET /field-settings 供渲染病人表單，但寫入必回 403（TC-006）
            assert (await reception.get("/api/v1/clinic/field-settings")).status_code == 200
            assert (
                await reception.put(
                    "/api/v1/clinic/field-settings",
                    json={
                        "items": [
                            {
                                "scope": "PATIENT",
                                "fieldKey": "notes",
                                "isVisible": False,
                                "isRequired": False,
                            }
                        ]
                    },
                    headers=CSRF_HEADERS,
                )
            ).status_code == 403
            assert (await admin.get("/api/v1/clinic/policies")).status_code == 403
            assert (
                await admin.patch(
                    "/api/v1/clinic/policies",
                    json={
                        "allowPasswordLogin": True,
                        "allowBadgeLogin": True,
                        "outpatientWorkflowMode": "ALLOW_SKIP_CHECKIN",
                    },
                    headers=CSRF_HEADERS,
                )
            ).status_code == 403

            # 3. TC-007：直打 API 送出 isVisible=False + isRequired=True 必回 400 FIELD_SETTING_RULE_VIOLATION
            contradiction_resp = await owner.put(
                "/api/v1/clinic/field-settings",
                json={
                    "items": [
                        {
                            "scope": "PATIENT",
                            "fieldKey": "notes",
                            "isVisible": False,
                            "isRequired": True,
                            "requiredRoles": list[str](),
                        }
                    ]
                },
                headers=CSRF_HEADERS,
            )
            assert contradiction_resp.status_code == 400
            assert contradiction_resp.json()["code"] == "FIELD_SETTING_RULE_VIOLATION"
            assert (
                contradiction_resp.json()["messageKey"]
                == "errors.clinic.hiddenFieldCannotBeRequired"
            )

            # 4. TC-002：負責人調整 PATIENT 規則（phone/address 切選填、notes 隱藏、emergency_contact 必填）並寫入稽核
            update_fields_resp = await owner.put(
                "/api/v1/clinic/field-settings",
                json={
                    "items": [
                        {
                            "scope": "PATIENT",
                            "fieldKey": "phone",
                            "isVisible": True,
                            "isRequired": False,
                            "requiredRoles": list[str](),
                        },
                        {
                            "scope": "PATIENT",
                            "fieldKey": "address",
                            "isVisible": True,
                            "isRequired": False,
                            "requiredRoles": list[str](),
                        },
                        {
                            "scope": "PATIENT",
                            "fieldKey": "notes",
                            "isVisible": False,
                            "isRequired": False,
                            "requiredRoles": list[str](),
                        },
                        {
                            "scope": "PATIENT",
                            "fieldKey": "emergency_contact",
                            "isVisible": True,
                            "isRequired": True,
                            "requiredRoles": list[str](),
                        },
                    ]
                },
                headers=CSRF_HEADERS,
            )
            assert update_fields_resp.status_code == 200
            updated_map = {
                item["fieldKey"]: item for item in update_fields_resp.json()["patientFields"]
            }
            assert updated_map["phone"]["isRequired"] is False
            assert updated_map["notes"]["isVisible"] is False
            assert updated_map["emergency_contact"]["isRequired"] is True

            # 5. TC-003 & TC-004：查詢預設政策為 STRICT_SEPARATED + allowDoctorEditVitalSigns=False，切換後留痕於安全稽核
            pol_get = await owner.get("/api/v1/clinic/policies")
            assert pol_get.status_code == 200
            pol_body = pol_get.json()
            assert pol_body["outpatientWorkflowMode"] == "STRICT_SEPARATED"
            assert pol_body["allowDoctorEditVitalSigns"] is False

            pol_patch = await owner.patch(
                "/api/v1/clinic/policies",
                json={
                    "allowPasswordLogin": True,
                    "allowBadgeLogin": True,
                    "outpatientWorkflowMode": "ALLOW_SKIP_CHECKIN",
                    "allowDoctorEditVitalSigns": True,
                },
                headers=CSRF_HEADERS,
            )
            assert pol_patch.status_code == 200
            assert pol_patch.json()["outpatientWorkflowMode"] == "ALLOW_SKIP_CHECKIN"
            assert pol_patch.json()["allowDoctorEditVitalSigns"] is True

            audit_resp = await owner.get(
                "/api/v1/audit-logs",
                params={"eventType": "CLINIC_POLICY_UPDATED"},
            )
            assert audit_resp.status_code == 200
            assert audit_resp.json()["total"] == 1
            log_item = audit_resp.json()["items"][0]
            assert log_item["beforeData"]["outpatientWorkflowMode"] == "STRICT_SEPARATED"
            assert log_item["afterData"]["outpatientWorkflowMode"] == "ALLOW_SKIP_CHECKIN"
            assert log_item["beforeData"]["allowDoctorEditVitalSigns"] is False
            assert log_item["afterData"]["allowDoctorEditVitalSigns"] is True
        finally:
            await owner.aclose()
            await admin.aclose()
            await reception.aclose()
    finally:
        await harness.close()


# 測試原因／保護點：驗證病人終身唯一 P 病歷號原子配發（含併發不撞號）、非本國籍／護照／入台證／新生兒建檔（TC-008~TC-010）、E1 證件硬阻擋 409（TC-011）、E2 無證件同姓名生日與同姓名電話軟警示 409 及 confirmDuplicate 二次確認（TC-012~TC-013）、五條件模糊快查（TC-014）、動態必填規則（TC-015）、編輯保持病歷號唯讀（TC-016）與零硬刪除端點（TC-005）。
# 開發文件出處：docs/prd/phase1_單一診所上線/done/02_掛號與候診/dev/pending/01_後台政策欄位擴充與病人臨床主檔/開發文件.md §API #5～#8、§流程 1、§測試與驗收條件 #3
async def test_patient_lifecycle_dedup_search_and_no_delete_e2e() -> None:
    harness = await create_auth_integration_harness()
    try:
        await harness.create_clinic_staff(
            email="owner@clinic.tw",
            display_name="王院長",
            roles=[ClinicRole.CLINIC_OWNER],
            password="OwnerPassword123!",
        )
        await harness.create_clinic_staff(
            email="reception@clinic.tw",
            display_name="吳櫃檯",
            roles=[ClinicRole.RECEPTIONIST],
            password="ReceptionPassword123!",
        )
        owner = await _login_client(harness, "owner@clinic.tw", "OwnerPassword123!")
        reception = await _login_client(harness, "reception@clinic.tw", "ReceptionPassword123!")
        try:
            # 1. TC-008：預設建檔配發 P000001
            p1_resp = await reception.post(
                "/api/v1/patients",
                json={
                    "name": "林志明",
                    "gender": "MALE",
                    "birthDate": "1985-03-15",
                    "phone": "0911-222-333",
                    "address": "台北市大安區仁愛路 10 號",
                    "idType": "NATIONAL_ID",
                    "idNumber": "a123456789",
                },
                headers=CSRF_HEADERS,
            )
            assert p1_resp.status_code == 201
            p1 = p1_resp.json()
            assert p1["chartNo"] == "P000001"
            assert p1["idNumber"] == "A123456789"
            assert p1["hasClinicalAlert"] is False

            # 2. TC-009 & TC-010：護照、入台證與無證件新生兒皆可順暢建檔
            p_passport = await reception.post(
                "/api/v1/patients",
                json={
                    "name": "Alexander Montgomery-Smith",
                    "gender": "MALE",
                    "birthDate": "1988-11-20",
                    "phone": "+81-90-1234-5678",
                    "address": "Grand Hyatt Taipei",
                    "idType": "PASSPORT",
                    "idNumber": "US987654321",
                },
                headers=CSRF_HEADERS,
            )
            assert p_passport.status_code == 201
            assert p_passport.json()["chartNo"] == "P000002"

            p_entry = await reception.post(
                "/api/v1/patients",
                json={
                    "name": "李港客",
                    "gender": "FEMALE",
                    "birthDate": "1995-04-10",
                    "phone": "+852-9123-4567",
                    "address": "台北君悅飯店",
                    "idType": "ENTRY_PERMIT",
                    "idNumber": "EP-2027-8888",
                },
                headers=CSRF_HEADERS,
            )
            assert p_entry.status_code == 201
            assert p_entry.json()["chartNo"] == "P000003"

            p_newborn = await reception.post(
                "/api/v1/patients",
                json={
                    "name": "王小明",
                    "gender": "MALE",
                    "birthDate": "1990-05-01",
                    "phone": "0912345678",
                    "address": "台北市信義區松仁路 88 號",
                    "idType": "NONE",
                    "idNumber": None,
                },
                headers=CSRF_HEADERS,
            )
            assert p_newborn.status_code == 201
            assert p_newborn.json()["chartNo"] == "P000004"

            # 3. TC-011（E1）：相同證件號 A123456789 硬阻擋 409 並帶回原病人摘要
            dup_doc_resp = await reception.post(
                "/api/v1/patients",
                json={
                    "name": "重複證件測試",
                    "gender": "MALE",
                    "birthDate": "1985-03-15",
                    "phone": "0988-777-666",
                    "address": "台北市",
                    "idType": "NATIONAL_ID",
                    "idNumber": "A123456789",
                },
                headers=CSRF_HEADERS,
            )
            assert dup_doc_resp.status_code == 409
            assert dup_doc_resp.json()["code"] == "PATIENT_DUPLICATE_DOCUMENT"
            assert dup_doc_resp.json()["details"]["existingPatient"]["chartNo"] == "P000001"

            # 4. TC-012（E2 同姓名＋同生日）：首次送出回 409 附 candidates 且未寫入 DB；帶 confirmDuplicate=True 始配新號
            dup_nb_resp = await reception.post(
                "/api/v1/patients",
                json={
                    "name": "王小明",
                    "gender": "MALE",
                    "birthDate": "1990-05-01",
                    "phone": "0999-000-111",
                    "address": "新北市板橋區",
                    "idType": "NONE",
                },
                headers=CSRF_HEADERS,
            )
            assert dup_nb_resp.status_code == 409
            assert dup_nb_resp.json()["code"] == "PATIENT_POTENTIAL_DUPLICATE"
            assert "NAME_AND_BIRTH_DATE" in dup_nb_resp.json()["details"]["matchReasons"]
            assert dup_nb_resp.json()["details"]["candidates"][0]["chartNo"] == "P000004"

            confirmed_nb = await reception.post(
                "/api/v1/patients",
                json={
                    "name": "王小明",
                    "gender": "MALE",
                    "birthDate": "1990-05-01",
                    "phone": "0999-000-111",
                    "address": "新北市板橋區",
                    "idType": "NONE",
                    "confirmDuplicate": True,
                },
                headers=CSRF_HEADERS,
            )
            assert confirmed_nb.status_code == 201
            assert confirmed_nb.json()["chartNo"] == "P000005"

            # 5. TC-013（E2 同姓名＋同電話不同生日）：亦觸發軟警示，二次確認後建檔
            dup_np_resp = await reception.post(
                "/api/v1/patients",
                json={
                    "name": "王小明",
                    "gender": "MALE",
                    "birthDate": "1991-06-06",
                    "phone": "0912345678",
                    "address": "台北市",
                    "idType": "NONE",
                },
                headers=CSRF_HEADERS,
            )
            assert dup_np_resp.status_code == 409
            assert "NAME_AND_PHONE" in dup_np_resp.json()["details"]["matchReasons"]

            confirmed_np = await reception.post(
                "/api/v1/patients",
                json={
                    "name": "王小明",
                    "gender": "MALE",
                    "birthDate": "1991-06-06",
                    "phone": "0912345678",
                    "address": "台北市",
                    "idType": "NONE",
                    "confirmDuplicate": True,
                },
                headers=CSRF_HEADERS,
            )
            assert confirmed_np.status_code == 201
            assert confirmed_np.json()["chartNo"] == "P000006"

            # 6. 併發建立 2 位新病人，確保原子配號絕不撞號
            conc_a, conc_b = await asyncio.gather(
                reception.post(
                    "/api/v1/patients",
                    json={
                        "name": "併發甲",
                        "gender": "FEMALE",
                        "birthDate": "1993-01-01",
                        "phone": "0910-111-111",
                        "address": "台北市",
                        "idType": "NONE",
                    },
                    headers=CSRF_HEADERS,
                ),
                reception.post(
                    "/api/v1/patients",
                    json={
                        "name": "併發乙",
                        "gender": "FEMALE",
                        "birthDate": "1994-02-02",
                        "phone": "0910-222-222",
                        "address": "台北市",
                        "idType": "NONE",
                    },
                    headers=CSRF_HEADERS,
                ),
            )
            assert conc_a.status_code == 201 and conc_b.status_code == 201
            assert conc_a.json()["chartNo"] != conc_b.json()["chartNo"]

            # 7. TC-014：五條件模糊快查（姓名／電話／證件號／生日／病歷號）
            for query_str, expected_chart in (
                ("林志明", "P000001"),
                ("0911-222", "P000001"),
                ("us987654", "P000002"),
                ("1995-04-10", "P000003"),
                ("p000004", "P000004"),
            ):
                search_resp = await reception.get("/api/v1/patients", params={"q": query_str})
                assert search_resp.status_code == 200
                charts = [row["chartNo"] for row in search_resp.json()["items"]]
                assert expected_chart in charts

            # 8. TC-015：負責人改設 emergency_contact 必填後，未填建檔被攔 400 REQUIRED_FIELD_MISSING，補填通過
            await owner.put(
                "/api/v1/clinic/field-settings",
                json={
                    "items": [
                        {
                            "scope": "PATIENT",
                            "fieldKey": "emergency_contact",
                            "isVisible": True,
                            "isRequired": True,
                            "requiredRoles": list[str](),
                        }
                    ]
                },
                headers=CSRF_HEADERS,
            )
            missing_emg = await reception.post(
                "/api/v1/patients",
                json={
                    "name": "急聯測試",
                    "gender": "FEMALE",
                    "birthDate": "1996-07-07",
                    "phone": "0933-444-555",
                    "address": "台北市",
                    "idType": "NONE",
                },
                headers=CSRF_HEADERS,
            )
            assert missing_emg.status_code == 400
            assert missing_emg.json()["code"] == "REQUIRED_FIELD_MISSING"
            assert "emergency_contact" in missing_emg.json()["details"]["missingFields"]

            # 9. TC-016：編輯既有病人維持病歷號終身唯讀不變
            patch_resp = await reception.patch(
                f"/api/v1/patients/{p1['id']}",
                json={
                    "name": "林志明",
                    "gender": "MALE",
                    "birthDate": "1985-03-15",
                    "phone": "0955-666-777",
                    "address": "台北市松山區民生東路 99 號",
                    "idType": "NATIONAL_ID",
                    "idNumber": "A123456789",
                    "emergencyContactName": "林太太",
                    "emergencyContactRelation": "配偶",
                    "emergencyContactPhone": "0955-888-999",
                },
                headers=CSRF_HEADERS,
            )
            assert patch_resp.status_code == 200
            assert patch_resp.json()["chartNo"] == "P000001"
            assert patch_resp.json()["phone"] == "0955-666-777"

            # 10. TC-005：嚴格不存在任何硬刪除病人端點（405 Method Not Allowed）
            del_resp = await owner.delete(
                f"/api/v1/patients/{p1['id']}",
                headers=CSRF_HEADERS,
            )
            assert del_resp.status_code == 405
        finally:
            await owner.aclose()
            await reception.aclose()
    finally:
        await harness.close()


# 測試原因／保護點：驗證初診健康背景與多家他院用藥（軟停用）、防窺 ⚠️ 過敏史 API 零明文外洩、醫／護／藥直接維護與軟解除 REMOVED 留痕（TC-024、TC-025）、純櫃檯 403 與負責人 0 秒 GRANT: ALLERGY_READ 唯讀授權、全域 audit_logs 零臨床明文洩漏，以及平台管理員全端點 403（TC-062 前置）。
# 開發文件出處：docs/prd/phase1_單一診所上線/done/02_掛號與候診/dev/pending/01_後台政策欄位擴充與病人臨床主檔/開發文件.md §API #9～#12、§流程 2～3、§測試與驗收條件 #3
async def test_clinical_background_anti_peep_allergies_rbac_and_platform_isolation_e2e() -> None:
    harness = await create_auth_integration_harness()
    try:
        await harness.create_clinic_staff(
            email="owner@clinic.tw",
            display_name="王院長",
            roles=[ClinicRole.CLINIC_OWNER],
            password="OwnerPassword123!",
        )
        await harness.create_clinic_staff(
            email="admin@clinic.tw",
            display_name="林主管",
            roles=[ClinicRole.ADMIN],
            password="AdminPassword123!",
        )
        await harness.create_clinic_staff(
            email="doctor@clinic.tw",
            display_name="陳醫師",
            roles=[ClinicRole.DOCTOR],
            password="DoctorPassword123!",
        )
        await harness.create_clinic_staff(
            email="nurse@clinic.tw",
            display_name="李護理師",
            roles=[ClinicRole.NURSE],
            password="NursePassword123!",
        )
        await harness.create_clinic_staff(
            email="pharmacist@clinic.tw",
            display_name="黃藥師",
            roles=[ClinicRole.PHARMACIST],
            password="PharmPassword123!",
        )
        reception_id = await harness.create_clinic_staff(
            email="reception@clinic.tw",
            display_name="吳櫃檯",
            roles=[ClinicRole.RECEPTIONIST],
            password="ReceptionPassword123!",
        )

        owner = await _login_client(harness, "owner@clinic.tw", "OwnerPassword123!")
        admin = await _login_client(harness, "admin@clinic.tw", "AdminPassword123!")
        doctor = await _login_client(harness, "doctor@clinic.tw", "DoctorPassword123!")
        nurse = await _login_client(harness, "nurse@clinic.tw", "NursePassword123!")
        pharmacist = await _login_client(harness, "pharmacist@clinic.tw", "PharmPassword123!")
        reception = await _login_client(harness, "reception@clinic.tw", "ReceptionPassword123!")
        platform = await _login_client(
            harness,
            harness.platform_email,
            harness.platform_password,
            is_platform=True,
        )

        try:
            # 1. 櫃檯建檔一位病人
            created = await reception.post(
                "/api/v1/patients",
                json={
                    "name": "陳小美",
                    "gender": "FEMALE",
                    "birthDate": "1992-08-18",
                    "phone": "0912345678",
                    "address": "台北市中山區",
                    "idType": "NONE",
                },
                headers=CSRF_HEADERS,
            )
            assert created.status_code == 201
            patient_id = created.json()["id"]

            # 2. 初診健康背景與 2 家以上他院用藥：純櫃檯與藥師寫入回 403，護理師可儲存並軟停用舊藥
            assert (
                await reception.get(f"/api/v1/patients/{patient_id}/clinical-background")
            ).status_code == 403
            assert (
                await pharmacist.put(
                    f"/api/v1/patients/{patient_id}/clinical-background",
                    json={"pastMedicalHistory": "越權測試", "externalMedications": []},
                    headers=CSRF_HEADERS,
                )
            ).status_code == 403

            bg_put = await nurse.put(
                f"/api/v1/patients/{patient_id}/clinical-background",
                json={
                    "pastMedicalHistory": "高血壓 5 年",
                    "surgicalHistory": "盲腸切除",
                    "familySocialHistory": "不菸不酒",
                    "specialNotes": "無 TOCC 異常",
                    "externalMedications": [
                        {
                            "sourceInstitutionName": "台大醫院心臟科",
                            "medicationText": "Amlodipine 5mg",
                            "dosageNote": "每日早上一顆",
                        },
                        {
                            "sourceInstitutionName": "長庚內分泌科",
                            "medicationText": "Metformin 500mg",
                            "dosageNote": "飯後一顆",
                        },
                    ],
                },
                headers=CSRF_HEADERS,
            )
            assert bg_put.status_code == 200
            meds_after_create = bg_put.json()["externalMedications"]
            assert len(meds_after_create) == 2
            keep_med_id = meds_after_create[0]["id"]

            # 移出第 2 筆他院用藥應採軟停用（isActive=False）留痕不消失
            bg_put2 = await nurse.put(
                f"/api/v1/patients/{patient_id}/clinical-background",
                json={
                    "pastMedicalHistory": "高血壓 5 年",
                    "surgicalHistory": "盲腸切除",
                    "familySocialHistory": "不菸不酒",
                    "specialNotes": "無 TOCC 異常",
                    "externalMedications": [
                        {
                            "id": keep_med_id,
                            "sourceInstitutionName": "台大醫院心臟科",
                            "medicationText": "Amlodipine 5mg",
                            "dosageNote": "每日早上一顆",
                        }
                    ],
                },
                headers=CSRF_HEADERS,
            )
            assert bg_put2.status_code == 200
            meds_after_deactivate = bg_put2.json()["externalMedications"]
            assert len(meds_after_deactivate) == 2
            assert sum(1 for m in meds_after_deactivate if m["isActive"]) == 1
            assert sum(1 for m in meds_after_deactivate if not m["isActive"]) == 1

            # 3. TC-024：護理師設 NKDA → 藥師改 HAS_ALLERGY（新增 2 筆藥物）→ 醫師新增重大臨床註記「懷孕」；純櫃檯 403
            nkda_resp = await nurse.put(
                f"/api/v1/patients/{patient_id}/allergies",
                json={"allergyStatus": "NKDA", "majorClinicalNotes": None, "items": []},
                headers=CSRF_HEADERS,
            )
            assert nkda_resp.status_code == 200
            assert nkda_resp.json()["allergyStatus"] == "NKDA"
            assert nkda_resp.json()["hasClinicalAlert"] is False

            # 三態防呆：HAS_ALLERGY 無項目回 400 ALLERGY_ITEMS_REQUIRED；NKDA 帶項目回 400 ALLERGY_STATUS_CONFLICT
            bad_has = await pharmacist.put(
                f"/api/v1/patients/{patient_id}/allergies",
                json={"allergyStatus": "HAS_ALLERGY", "items": []},
                headers=CSRF_HEADERS,
            )
            assert bad_has.status_code == 400
            assert bad_has.json()["code"] == "ALLERGY_ITEMS_REQUIRED"

            bad_nkda = await pharmacist.put(
                f"/api/v1/patients/{patient_id}/allergies",
                json={
                    "allergyStatus": "NKDA",
                    "items": [{"substance": "Penicillin"}],
                },
                headers=CSRF_HEADERS,
            )
            assert bad_nkda.status_code == 400
            assert bad_nkda.json()["code"] == "ALLERGY_STATUS_CONFLICT"

            pharm_put = await pharmacist.put(
                f"/api/v1/patients/{patient_id}/allergies",
                json={
                    "allergyStatus": "HAS_ALLERGY",
                    "majorClinicalNotes": None,
                    "items": [
                        {
                            "substance": "Penicillin",
                            "category": "MEDICATION",
                            "reaction": "全身蕁麻疹",
                            "severity": "SEVERE",
                        },
                        {
                            "substance": "NSAIDs",
                            "category": "MEDICATION",
                            "reaction": "眼皮水腫",
                            "severity": "MODERATE",
                        },
                    ],
                },
                headers=CSRF_HEADERS,
            )
            assert pharm_put.status_code == 200
            active_items = pharm_put.json()["activeItems"]
            assert len(active_items) == 2
            keep_allergy = active_items[0]
            remove_allergy = active_items[1]

            doc_put = await doctor.put(
                f"/api/v1/patients/{patient_id}/allergies",
                json={
                    "allergyStatus": "HAS_ALLERGY",
                    "majorClinicalNotes": "懷孕 12 週，避開妊娠禁忌藥",
                    "items": [
                        {
                            "id": keep_allergy["id"],
                            "substance": keep_allergy["substance"],
                            "category": keep_allergy["category"],
                            "reaction": keep_allergy["reaction"],
                            "severity": keep_allergy["severity"],
                        },
                        {
                            "id": remove_allergy["id"],
                            "substance": remove_allergy["substance"],
                            "category": remove_allergy["category"],
                            "reaction": remove_allergy["reaction"],
                            "severity": remove_allergy["severity"],
                        },
                    ],
                },
                headers=CSRF_HEADERS,
            )
            assert doc_put.status_code == 200
            assert doc_put.json()["majorClinicalNotes"] == "懷孕 12 週，避開妊娠禁忌藥"

            # 4. 防窺驗證：GET /patients 與 GET /patients/{id} 僅回傳 hasClinicalAlert=True，絕不含 Penicillin / 懷孕明文
            list_resp = await reception.get("/api/v1/patients", params={"q": "陳小美"})
            assert list_resp.status_code == 200
            assert list_resp.json()["items"][0]["hasClinicalAlert"] is True
            assert "Penicillin" not in list_resp.text
            assert "懷孕" not in list_resp.text

            detail_resp = await reception.get(f"/api/v1/patients/{patient_id}")
            assert detail_resp.status_code == 200
            assert detail_resp.json()["hasClinicalAlert"] is True
            assert detail_resp.json()["canViewAllergies"] is False
            assert detail_resp.json()["canEditAllergies"] is False
            assert "Penicillin" not in detail_resp.text
            assert "懷孕" not in detail_resp.text

            # 純櫃檯未授權讀／寫過敏史皆回 403
            assert (
                await reception.get(f"/api/v1/patients/{patient_id}/allergies")
            ).status_code == 403
            assert (
                await reception.put(
                    f"/api/v1/patients/{patient_id}/allergies",
                    json={"allergyStatus": "NKDA", "items": []},
                    headers=CSRF_HEADERS,
                )
            ).status_code == 403

            # 5. Hybrid RBAC 0 秒生效：負責人 GRANT: ALLERGY_READ 給櫃檯 → 免重登即可展開唯讀，但編輯仍 403
            grant_resp = await owner.patch(
                f"/api/v1/staff/{reception_id}",
                json={
                    "displayName": "吳櫃檯",
                    "email": "reception@clinic.tw",
                    "roles": ["RECEPTIONIST"],
                    "permissionOverrides": [{"permission": "ALLERGY_READ", "effect": "GRANT"}],
                },
                headers=CSRF_HEADERS,
            )
            assert grant_resp.status_code == 200
            granted_get = await reception.get(f"/api/v1/patients/{patient_id}/allergies")
            assert granted_get.status_code == 200
            assert granted_get.json()["canEdit"] is False
            assert len(granted_get.json()["activeItems"]) == 2
            assert (
                await reception.put(
                    f"/api/v1/patients/{patient_id}/allergies",
                    json={"allergyStatus": "NKDA", "items": []},
                    headers=CSRF_HEADERS,
                )
            ).status_code == 403

            # 6. TC-025：醫師軟解除其中 1 筆過敏項，現行剩 1 筆、removedItems 留存 1 筆＋解除原因與操作者、logs 完整留痕
            remove_resp = await doctor.put(
                f"/api/v1/patients/{patient_id}/allergies",
                json={
                    "allergyStatus": "HAS_ALLERGY",
                    "majorClinicalNotes": "懷孕 12 週，避開妊娠禁忌藥",
                    "items": [
                        {
                            "id": keep_allergy["id"],
                            "substance": keep_allergy["substance"],
                            "category": keep_allergy["category"],
                            "reaction": keep_allergy["reaction"],
                            "severity": keep_allergy["severity"],
                        }
                    ],
                    "removals": [{"itemId": remove_allergy["id"], "reason": "確認誤植"}],
                },
                headers=CSRF_HEADERS,
            )
            assert remove_resp.status_code == 200
            rem_body = remove_resp.json()
            assert len(rem_body["activeItems"]) == 1
            assert rem_body["activeItems"][0]["substance"] == "Penicillin"
            assert len(rem_body["removedItems"]) == 1
            assert rem_body["removedItems"][0]["substance"] == "NSAIDs"
            assert rem_body["removedItems"][0]["status"] == "REMOVED"
            assert rem_body["removedItems"][0]["removalReason"] == "確認誤植"
            assert rem_body["removedItems"][0]["removedByName"] == "陳醫師"
            assert len(rem_body["logs"]) >= 4
            assert rem_body["logs"][0]["actionType"] == "ALLERGY_ITEM_REMOVED"

            # 7. 隱私隔離核心驗證（D-06）：Admin 查全域 audit_logs 時絕不出現任何 Penicillin／懷孕／Amlodipine 明文
            admin_audit = await admin.get("/api/v1/audit-logs")
            assert admin_audit.status_code == 200
            assert "Penicillin" not in admin_audit.text
            assert "NSAIDs" not in admin_audit.text
            assert "懷孕" not in admin_audit.text
            assert "Amlodipine" not in admin_audit.text
            assert "高血壓" not in admin_audit.text

            # 8. 平台管理員零臨床權限：呼叫所有 PRD 02 病人端點一律 403
            assert (await platform.get("/api/v1/patients")).status_code == 403
            assert (await platform.get(f"/api/v1/patients/{patient_id}")).status_code == 403
            assert (
                await platform.get(f"/api/v1/patients/{patient_id}/clinical-background")
            ).status_code == 403
            assert (
                await platform.get(f"/api/v1/patients/{patient_id}/allergies")
            ).status_code == 403
        finally:
            for cli in (owner, admin, doctor, nurse, pharmacist, reception, platform):
                await cli.aclose()
    finally:
        await harness.close()
