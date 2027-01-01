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
) -> AsyncClient:
    client = AsyncClient(
        transport=ASGITransport(app=harness.app),
        base_url="http://testserver",
    )
    resp = await client.post(
        "/api/v1/auth/login/password",
        json={"email": email, "password": password},
        headers=CSRF_HEADERS,
    )
    assert resp.status_code == 200, resp.text
    return client


# 測試原因／保護點：驗證診所基本資料 CRUD（含醫事機構代碼 10 碼英數字驗證、診所預設語系單一出口）、後台欄位規則引擎（隱藏自動清必填、管藥永選填、執業執照依角色動態必填）跨模組連動，以及 Admin 不可改設定與看不到高敏感欄位規則稽核。
# 開發文件出處：docs/prd/phase1_單一診所上線/done/01_診所底座與帳號權限/dev/pending/03_診所設定權限微調與員工管理/開發文件.md §API #1～#4、§測試與驗收條件 #3
async def test_clinic_profile_and_field_settings_e2e() -> None:
    harness = await create_auth_integration_harness()
    try:
        await harness.create_clinic_staff(
            email="owner@clinic.tw",
            display_name="王院長",
            roles=[ClinicRole.CLINIC_OWNER, ClinicRole.DOCTOR],
            password="OwnerPassword123!",
            badge_code="OWN-0001",
        )
        await harness.create_clinic_staff(
            email="admin@clinic.tw",
            display_name="林主管",
            roles=[ClinicRole.ADMIN],
            password="AdminPassword123!",
        )

        owner_client = await _login_client(harness, "owner@clinic.tw", "OwnerPassword123!")
        admin_client = await _login_client(harness, "admin@clinic.tw", "AdminPassword123!")

        try:
            # 1. Admin 可唯讀查診所資料與欄位規則，但修改資料、修改欄位規則或讀高權限政策一律 403
            admin_profile_get = await admin_client.get("/api/v1/clinic/profile")
            assert admin_profile_get.status_code == 200
            admin_fields_get = await admin_client.get("/api/v1/clinic/field-settings")
            assert admin_fields_get.status_code == 200

            assert (
                await admin_client.patch(
                    "/api/v1/clinic/profile",
                    json={
                        "name": "非法修改",
                        "address": "地址",
                        "phone": "02-1111",
                        "defaultLocale": "zh-TW",
                    },
                    headers=CSRF_HEADERS,
                )
            ).status_code == 403
            empty_roles: list[str] = []
            assert (
                await admin_client.put(
                    "/api/v1/clinic/field-settings",
                    json={
                        "items": [
                            {
                                "scope": "CLINIC",
                                "fieldKey": "specialty",
                                "isVisible": False,
                                "isRequired": False,
                                "requiredRoles": empty_roles,
                            }
                        ]
                    },
                    headers=CSRF_HEADERS,
                )
            ).status_code == 403
            assert (await admin_client.get("/api/v1/clinic/policies")).status_code == 403

            # 2. 醫事機構代碼非法（9 碼）必回 400 INVALID_INSTITUTION_CODE；10 碼英數字轉大寫儲存成功
            bad_code_resp = await owner_client.patch(
                "/api/v1/clinic/profile",
                json={
                    "name": "仁愛家醫診所",
                    "address": "台北市大安區仁愛路 100 號",
                    "phone": "02-2700-9999",
                    "defaultLocale": "zh-TW",
                    "institutionCode": "123456789",
                },
                headers=CSRF_HEADERS,
            )
            assert bad_code_resp.status_code == 400
            assert bad_code_resp.json()["code"] == "INVALID_INSTITUTION_CODE"

            ok_profile_resp = await owner_client.patch(
                "/api/v1/clinic/profile",
                json={
                    "name": "仁愛家醫診所",
                    "address": "台北市大安區仁愛路 100 號",
                    "phone": "02-2700-9999",
                    "defaultLocale": "en",
                    "responsibleDoctorName": "王明德",
                    "institutionCode": "ab35010001",
                    "specialty": "家醫科",
                    "practiceLicenseNumber": "北市衛醫字第1140001號",
                },
                headers=CSRF_HEADERS,
            )
            assert ok_profile_resp.status_code == 200
            profile_body = ok_profile_resp.json()
            assert profile_body["institutionCode"] == "AB35010001"
            assert profile_body["defaultLocale"] == "en"

            # 3. 欄位規則：管制藥品設必填必回 400 FIELD_SETTING_RULE_VIOLATION
            bad_rule_resp = await owner_client.put(
                "/api/v1/clinic/field-settings",
                json={
                    "items": [
                        {
                            "scope": "STAFF",
                            "fieldKey": "controlled_drug_license_number",
                            "isVisible": True,
                            "isRequired": True,
                            "requiredRoles": empty_roles,
                        }
                    ]
                },
                headers=CSRF_HEADERS,
            )
            assert bad_rule_resp.status_code == 400
            assert bad_rule_resp.json()["code"] == "FIELD_SETTING_RULE_VIOLATION"

            # 4. TC-007：直打 API 送出隱藏＋必填矛盾組合必回 400 FIELD_SETTING_RULE_VIOLATION
            hidden_required_resp = await owner_client.put(
                "/api/v1/clinic/field-settings",
                json={
                    "items": [
                        {
                            "scope": "CLINIC",
                            "fieldKey": "specialty",
                            "isVisible": False,
                            "isRequired": True,
                            "requiredRoles": empty_roles,
                        }
                    ]
                },
                headers=CSRF_HEADERS,
            )
            assert hidden_required_resp.status_code == 400
            assert hidden_required_resp.json()["code"] == "FIELD_SETTING_RULE_VIOLATION"
            assert (
                hidden_required_resp.json()["messageKey"]
                == "errors.clinic.hiddenFieldCannotBeRequired"
            )

            # 4b. 設定執業執照對 DOCTOR 必填、specialty 隱藏（isRequired=False）、responsible_doctor_name 必填
            rule_update_resp = await owner_client.put(
                "/api/v1/clinic/field-settings",
                json={
                    "items": [
                        {
                            "scope": "CLINIC",
                            "fieldKey": "specialty",
                            "isVisible": False,
                            "isRequired": False,
                            "requiredRoles": empty_roles,
                        },
                        {
                            "scope": "CLINIC",
                            "fieldKey": "responsible_doctor_name",
                            "isVisible": True,
                            "isRequired": True,
                            "requiredRoles": empty_roles,
                        },
                        {
                            "scope": "STAFF",
                            "fieldKey": "medical_license_number",
                            "isVisible": True,
                            "isRequired": False,
                            "requiredRoles": ["DOCTOR"],
                        },
                    ]
                },
                headers=CSRF_HEADERS,
            )
            assert rule_update_resp.status_code == 200
            rules_body = rule_update_resp.json()
            specialty_rule = next(
                item for item in rules_body["clinicFields"] if item["fieldKey"] == "specialty"
            )
            assert specialty_rule["isVisible"] is False
            assert specialty_rule["isRequired"] is False

            # 5. 跨模組連動：建立 DOCTOR 未填執業執照必擋 400 REQUIRED_FIELD_MISSING；建立 RECEPTIONIST 則放行
            missing_doc_resp = await owner_client.post(
                "/api/v1/staff",
                json={
                    "displayName": "新進醫師",
                    "email": "new.doc@clinic.tw",
                    "roles": ["DOCTOR"],
                },
                headers=CSRF_HEADERS,
            )
            assert missing_doc_resp.status_code == 400
            assert missing_doc_resp.json()["code"] == "REQUIRED_FIELD_MISSING"

            ok_reception_resp = await owner_client.post(
                "/api/v1/staff",
                json={
                    "displayName": "新進櫃檯",
                    "email": "new.desk@clinic.tw",
                    "roles": ["RECEPTIONIST"],
                },
                headers=CSRF_HEADERS,
            )
            assert ok_reception_resp.status_code == 201

            # 6. 高敏感 CLINIC_FIELD_SETTINGS_UPDATED 稽核僅負責人可見，Admin SQL 層完全隱藏
            owner_audit = await owner_client.get(
                "/api/v1/audit-logs",
                params={"eventType": "CLINIC_FIELD_SETTINGS_UPDATED"},
            )
            assert owner_audit.status_code == 200
            assert owner_audit.json()["total"] == 1

            admin_audit = await admin_client.get(
                "/api/v1/audit-logs",
                params={"eventType": "CLINIC_FIELD_SETTINGS_UPDATED"},
            )
            assert admin_audit.status_code == 200
            assert admin_audit.json()["total"] == 0
        finally:
            await owner_client.aclose()
            await admin_client.aclose()
    finally:
        await harness.close()


# 測試原因／保護點：驗證高權限政策 E3（全關阻擋）、E4（無綁卡負責人禁關帳密）、綁卡後成功切僅卡模式，以及關帳密與解綁最後負責人卡片併發時由 FOR UPDATE 序列化防止雙過造成全院鎖死。
# 開發文件出處：docs/prd/phase1_單一診所上線/done/01_診所底座與帳號權限/dev/pending/03_診所設定權限微調與員工管理/開發文件.md §API #5～#6、§流程 1、§測試與驗收條件 #3（對齊 01_03/D-06）
async def test_clinic_policies_e3_e4_and_for_update_concurrency() -> None:
    harness = await create_auth_integration_harness()
    try:
        owner_id = await harness.create_clinic_staff(
            email="owner@clinic.tw",
            display_name="王院長",
            roles=[ClinicRole.CLINIC_OWNER],
            password="OwnerPassword123!",
        )
        owner_client_a = await _login_client(harness, "owner@clinic.tw", "OwnerPassword123!")
        owner_client_b = await _login_client(harness, "owner@clinic.tw", "OwnerPassword123!")

        try:
            # 1. E3：兩種登入方式不可同時關閉
            e3_resp = await owner_client_a.patch(
                "/api/v1/clinic/policies",
                json={"allowPasswordLogin": False, "allowBadgeLogin": False},
                headers=CSRF_HEADERS,
            )
            assert e3_resp.status_code == 400
            assert e3_resp.json()["code"] == "AT_LEAST_ONE_LOGIN_METHOD_REQUIRED"

            # 2. E4：尚無已綁員工卡之負責人時，禁止關閉帳密登入
            e4_resp = await owner_client_a.patch(
                "/api/v1/clinic/policies",
                json={"allowPasswordLogin": False, "allowBadgeLogin": True},
                headers=CSRF_HEADERS,
            )
            assert e4_resp.status_code == 400
            assert e4_resp.json()["code"] == "OWNER_BADGE_REQUIRED_BEFORE_DISABLE_PASSWORD"

            # 3. 負責人綁定員工卡後，安全指標更新為 1 並可驗證併發序列化（關帳密 vs 解綁最後負責人卡片不可雙過）
            bind_resp = await owner_client_a.put(
                f"/api/v1/staff/{owner_id}/badge",
                json={"badgeCode": "OWNER-BADGE-8888"},
                headers=CSRF_HEADERS,
            )
            assert bind_resp.status_code == 200

            policy_get = await owner_client_a.get("/api/v1/clinic/policies")
            assert policy_get.status_code == 200
            assert policy_get.json()["activeBadgedOwnerCount"] == 1

            # 併發送出「關閉帳密登入」與「解綁最後一位負責人卡片」：FOR UPDATE 序列化必保證不可能兩邊同時 200 造成全院鎖死
            disable_pwd_resp, unbind_resp = await asyncio.gather(
                owner_client_a.patch(
                    "/api/v1/clinic/policies",
                    json={"allowPasswordLogin": False, "allowBadgeLogin": True},
                    headers=CSRF_HEADERS,
                ),
                owner_client_b.delete(
                    f"/api/v1/staff/{owner_id}/badge",
                    headers=CSRF_HEADERS,
                ),
            )
            statuses = sorted([disable_pwd_resp.status_code, unbind_resp.status_code])
            assert statuses == [200, 400], (disable_pwd_resp.text, unbind_resp.text)

            # 無論先後順序，最終絕不會出現「allowPasswordLogin=False 且 activeBadgedOwnerCount=0」之全院死鎖狀態
            final_policy = (await owner_client_a.get("/api/v1/clinic/policies")).json()
            assert final_policy["allowPasswordLogin"] or final_policy["activeBadgedOwnerCount"] >= 1
        finally:
            await owner_client_a.aclose()
            await owner_client_b.aclose()
    finally:
        await harness.close()


# 測試原因／保護點：驗證員工全生命週期防線（E1/E2/防自鎖/E5 擴大防護/E7 換綁臨時卡/E8 重複卡號/E10 重複 Email 含已停用、停用 0 秒撤銷 Session＋實體卡回收重綁、僅卡模式仍可重設臨時密碼並撤銷舊 Session）。
# 開發文件出處：docs/prd/phase1_單一診所上線/done/01_診所底座與帳號權限/dev/pending/03_診所設定權限微調與員工管理/開發文件.md §API #8～#16、§流程 2～4、§測試與驗收條件 #3
async def test_staff_lifecycle_badges_and_security_guards_e2e() -> None:
    harness = await create_auth_integration_harness()
    try:
        owner1_id = await harness.create_clinic_staff(
            email="owner1@clinic.tw",
            display_name="王院長",
            roles=[ClinicRole.CLINIC_OWNER],
            password="OwnerPassword123!",
            badge_code="OWN-CARD-0001",
        )
        owner2_id = await harness.create_clinic_staff(
            email="owner2@clinic.tw",
            display_name="副院長",
            roles=[ClinicRole.CLINIC_OWNER],
            password="OwnerPassword123!",
        )
        admin_id = await harness.create_clinic_staff(
            email="admin@clinic.tw",
            display_name="林主管",
            roles=[ClinicRole.ADMIN],
            password="AdminPassword123!",
        )

        owner1_client = await _login_client(harness, "owner1@clinic.tw", "OwnerPassword123!")
        admin_client = await _login_client(harness, "admin@clinic.tw", "AdminPassword123!")

        try:
            # 1. E2：Admin 列表看得到負責人（canManage=False），且對負責人所有寫入操作皆回 403
            list_resp = await admin_client.get("/api/v1/staff")
            assert list_resp.status_code == 200
            owner_row = next(
                item for item in list_resp.json()["items"] if item["id"] == str(owner1_id)
            )
            assert owner_row["isClinicOwner"] is True
            assert owner_row["canManage"] is False

            assert (
                await admin_client.patch(
                    f"/api/v1/staff/{owner1_id}",
                    json={
                        "displayName": "竄改院長",
                        "email": "owner1@clinic.tw",
                        "roles": ["DOCTOR"],
                    },
                    headers=CSRF_HEADERS,
                )
            ).status_code == 403
            assert (
                await admin_client.post(
                    f"/api/v1/staff/{owner1_id}/deactivate", headers=CSRF_HEADERS
                )
            ).status_code == 403
            assert (
                await admin_client.post(
                    f"/api/v1/staff/{owner1_id}/reset-password", headers=CSRF_HEADERS
                )
            ).status_code == 403
            assert (
                await admin_client.delete(f"/api/v1/staff/{owner1_id}/badge", headers=CSRF_HEADERS)
            ).status_code == 403
            # Admin 不可建 CLINIC_OWNER 或傳入個人權限覆寫
            assert (
                await admin_client.post(
                    "/api/v1/staff",
                    json={
                        "displayName": "越權負責人",
                        "email": "hack@clinic.tw",
                        "roles": ["CLINIC_OWNER"],
                    },
                    headers=CSRF_HEADERS,
                )
            ).status_code == 403
            assert (
                await admin_client.post(
                    "/api/v1/staff",
                    json={
                        "displayName": "越權覆寫",
                        "email": "hack2@clinic.tw",
                        "roles": ["RECEPTIONIST"],
                        "permissionOverrides": [
                            {"permission": "CLINIC_POLICY_MANAGE", "effect": "GRANT"}
                        ],
                    },
                    headers=CSRF_HEADERS,
                )
            ).status_code == 403

            # 2. 防手滑自鎖：禁止停用自己、拔除自己管理職、對自己 DENY 核心權限、重設自己臨時密碼
            assert (
                await owner1_client.post(
                    f"/api/v1/staff/{owner1_id}/deactivate", headers=CSRF_HEADERS
                )
            ).json()["code"] == "CANNOT_DEACTIVATE_SELF"
            assert (
                await owner1_client.patch(
                    f"/api/v1/staff/{owner1_id}",
                    json={
                        "displayName": "王院長",
                        "email": "owner1@clinic.tw",
                        "roles": ["DOCTOR"],
                    },
                    headers=CSRF_HEADERS,
                )
            ).json()["code"] == "CANNOT_REMOVE_OWN_MANAGEMENT_ROLE"
            assert (
                await owner1_client.patch(
                    f"/api/v1/staff/{owner1_id}",
                    json={
                        "displayName": "王院長",
                        "email": "owner1@clinic.tw",
                        "roles": ["CLINIC_OWNER"],
                        "permissionOverrides": [
                            {"permission": "STAFF_MANAGE_ALL", "effect": "DENY"}
                        ],
                    },
                    headers=CSRF_HEADERS,
                )
            ).json()["code"] == "CANNOT_DENY_OWN_CRITICAL_PERMISSION"
            assert (
                await owner1_client.post(
                    f"/api/v1/staff/{owner1_id}/reset-password", headers=CSRF_HEADERS
                )
            ).json()["code"] == "CANNOT_RESET_OWN_PASSWORD_HERE"

            # 3. 切為「僅員工卡模式」後測試 E5 擴大防護（此時只有 owner1 有綁卡，owner2 未綁卡）
            switch_resp = await owner1_client.patch(
                "/api/v1/clinic/policies",
                json={"allowPasswordLogin": False, "allowBadgeLogin": True},
                headers=CSRF_HEADERS,
            )
            assert switch_resp.status_code == 200

            # owner2 嘗試掛失、停用、拔除 owner1（最後一位有綁卡之有效負責人）皆須被 E5 擋下
            owner2_client = AsyncClient(
                transport=ASGITransport(app=harness.app), base_url="http://testserver"
            )
            # 先讓 owner2 綁一張卡暫登入或改測 owner1 先換綁再驗證
            # 測試 E5 換綁不斷鏈：owner1 可直接 PUT /badge 原子覆蓋為臨時備用卡（E7）
            e7_replace = await owner1_client.put(
                f"/api/v1/staff/{owner1_id}/badge",
                json={"badgeCode": "OWN-TEMP-9999"},
                headers=CSRF_HEADERS,
            )
            assert e7_replace.status_code == 200
            assert e7_replace.json()["badgeDisplayHint"] == "****9999"

            # 舊卡立即失效、新臨時卡可登入
            assert (
                await owner2_client.post(
                    "/api/v1/auth/login/badge",
                    json={"badgeCode": "OWN-CARD-0001"},
                    headers=CSRF_HEADERS,
                )
            ).status_code == 401
            assert (
                await owner2_client.post(
                    "/api/v1/auth/login/badge",
                    json={"badgeCode": "OWN-TEMP-9999"},
                    headers=CSRF_HEADERS,
                )
            ).status_code == 200
            await owner2_client.aclose()

            # 掛失最後一位已綁卡負責人必被 E5 攔截
            e5_unbind = await owner1_client.delete(
                f"/api/v1/staff/{owner1_id}/badge", headers=CSRF_HEADERS
            )
            assert e5_unbind.status_code == 400
            assert e5_unbind.json()["code"] == "LAST_BADGED_OWNER_PROTECTED"

            # 給 owner2 綁卡後，用 owner2 驗證 E5 擴大防護（解綁 owner2 自己後再嘗試停用/拔除 owner1）
            # 先測試 owner2 登入方式：先幫 owner2 綁卡
            assert (
                await owner1_client.put(
                    f"/api/v1/staff/{owner2_id}/badge",
                    json={"badgeCode": "OWN2-CARD-2222"},
                    headers=CSRF_HEADERS,
                )
            ).status_code == 200
            owner2_badge_client = AsyncClient(
                transport=ASGITransport(app=harness.app), base_url="http://testserver"
            )
            assert (
                await owner2_badge_client.post(
                    "/api/v1/auth/login/badge",
                    json={"badgeCode": "OWN2-CARD-2222"},
                    headers=CSRF_HEADERS,
                )
            ).status_code == 200
            # 解綁 owner2 卡片（剩 owner1 唯一已綁卡負責人），owner2 Session 仍在線
            assert (
                await owner1_client.delete(f"/api/v1/staff/{owner2_id}/badge", headers=CSRF_HEADERS)
            ).status_code == 200
            # 此時 owner2 試圖停用或拔除 owner1 的負責人角色 → 必觸發 E5 擴大防護 LAST_BADGED_OWNER_PROTECTED
            assert (
                await owner2_badge_client.post(
                    f"/api/v1/staff/{owner1_id}/deactivate", headers=CSRF_HEADERS
                )
            ).json()["code"] == "LAST_BADGED_OWNER_PROTECTED"
            assert (
                await owner2_badge_client.patch(
                    f"/api/v1/staff/{owner1_id}",
                    json={
                        "displayName": "王院長",
                        "email": "owner1@clinic.tw",
                        "roles": ["DOCTOR"],
                    },
                    headers=CSRF_HEADERS,
                )
            ).json()["code"] == "LAST_BADGED_OWNER_PROTECTED"
            await owner2_badge_client.aclose()

            # 4. 僅員工卡模式下建檔（不核發密碼）＋選配現場同步綁卡，且仍允許重設臨時密碼並 0 秒踢下線
            create_badge_only = await owner1_client.post(
                "/api/v1/staff",
                json={
                    "displayName": "護理師小張",
                    "email": "nurse@clinic.tw",
                    "roles": ["NURSE"],
                    "badgeCode": "NURSE-CARD-1111",
                },
                headers=CSRF_HEADERS,
            )
            assert create_badge_only.status_code == 201
            nurse_body = create_badge_only.json()
            assert nurse_body["temporaryPassword"] is None
            assert nurse_body["staff"]["hasPasswordSet"] is False
            assert nurse_body["staff"]["badgeDisplayHint"] == "****1111"
            nurse_id = nurse_body["staff"]["id"]

            # E8 重複卡號防呆（綁他人 409 BADGE_ALREADY_BOUND；綁自己 409 BADGE_ALREADY_BOUND_TO_SAME_USER）
            assert (
                await owner1_client.put(
                    f"/api/v1/staff/{admin_id}/badge",
                    json={"badgeCode": "NURSE-CARD-1111"},
                    headers=CSRF_HEADERS,
                )
            ).json()["code"] == "BADGE_ALREADY_BOUND"
            assert (
                await owner1_client.put(
                    f"/api/v1/staff/{nurse_id}/badge",
                    json={"badgeCode": "NURSE-CARD-1111"},
                    headers=CSRF_HEADERS,
                )
            ).json()["code"] == "BADGE_ALREADY_BOUND_TO_SAME_USER"

            # 護理師刷卡登入後，僅員工卡模式下重設其臨時密碼仍須成功並 0 秒撤銷其舊 Session（對齊 D-11）
            nurse_client = AsyncClient(
                transport=ASGITransport(app=harness.app), base_url="http://testserver"
            )
            assert (
                await nurse_client.post(
                    "/api/v1/auth/login/badge",
                    json={"badgeCode": "NURSE-CARD-1111"},
                    headers=CSRF_HEADERS,
                )
            ).status_code == 200
            reset_resp = await owner1_client.post(
                f"/api/v1/staff/{nurse_id}/reset-password", headers=CSRF_HEADERS
            )
            assert reset_resp.status_code == 200
            assert len(reset_resp.json()["temporaryPassword"]) >= 12
            assert reset_resp.json()["revokedSessionCount"] >= 1
            assert (await nurse_client.get("/api/v1/auth/me")).status_code == 401

            # 5. 護理師再次刷卡登入 → 停用後 0 秒踢下線、實體卡物理清空可回收給他人、E10 仍擋重複 Email、復用維持未綁卡
            assert (
                await nurse_client.post(
                    "/api/v1/auth/login/badge",
                    json={"badgeCode": "NURSE-CARD-1111"},
                    headers=CSRF_HEADERS,
                )
            ).status_code == 200
            deact_resp = await owner1_client.post(
                f"/api/v1/staff/{nurse_id}/deactivate", headers=CSRF_HEADERS
            )
            assert deact_resp.status_code == 200
            assert deact_resp.json()["isActive"] is False
            assert deact_resp.json()["hasBoundBadge"] is False
            assert (await nurse_client.get("/api/v1/auth/me")).status_code == 401
            await nurse_client.aclose()

            # 原實體卡可立即安全回收綁給 admin
            recycle_resp = await owner1_client.put(
                f"/api/v1/staff/{admin_id}/badge",
                json={"badgeCode": "NURSE-CARD-1111"},
                headers=CSRF_HEADERS,
            )
            assert recycle_resp.status_code == 200
            assert recycle_resp.json()["badgeDisplayHint"] == "****1111"

            # E10：已停用帳號的 Email 仍不可重複建檔
            e10_resp = await owner1_client.post(
                "/api/v1/staff",
                json={
                    "displayName": "撞信箱",
                    "email": "NURSE@clinic.tw",
                    "roles": ["NURSE"],
                },
                headers=CSRF_HEADERS,
            )
            assert e10_resp.status_code == 409
            assert e10_resp.json()["code"] == "EMAIL_ALREADY_EXISTS"

            # 重新啟用後維持未綁卡狀態
            react_resp = await owner1_client.post(
                f"/api/v1/staff/{nurse_id}/reactivate", headers=CSRF_HEADERS
            )
            assert react_resp.status_code == 200
            assert react_resp.json()["isActive"] is True
            assert react_resp.json()["hasBoundBadge"] is False

            # 6. E1：先開回帳密並停用 owner2，確認不可再把最後一位負責人剝奪核心管理權
            assert (
                await owner1_client.patch(
                    "/api/v1/clinic/policies",
                    json={"allowPasswordLogin": True, "allowBadgeLogin": True},
                    headers=CSRF_HEADERS,
                )
            ).status_code == 200
            assert (
                await owner1_client.post(
                    f"/api/v1/staff/{owner2_id}/deactivate", headers=CSRF_HEADERS
                )
            ).status_code == 200
            # 最後一位負責人已無其他負責人，嘗試重設／復用等確認狀態正常；先還原 owner2 並將 owner2 拿掉核心管理權，驗證最後負責人保底
            assert (
                await owner1_client.post(
                    f"/api/v1/staff/{owner2_id}/reactivate", headers=CSRF_HEADERS
                )
            ).status_code == 200
            assert (
                await owner1_client.patch(
                    f"/api/v1/staff/{owner2_id}",
                    json={
                        "displayName": "副院長",
                        "email": "owner2@clinic.tw",
                        "roles": ["CLINIC_OWNER"],
                        "permissionOverrides": [
                            {"permission": "CLINIC_POLICY_MANAGE", "effect": "DENY"}
                        ],
                    },
                    headers=CSRF_HEADERS,
                )
            ).status_code == 200
            # 此時 owner2 已不具完整 4 項核心管理權，owner2 嘗試停用 owner1 必被 E1 擋下
            owner2_pwd_client = await _login_client(
                harness, "owner2@clinic.tw", "OwnerPassword123!"
            )
            e1_strip_guard = await owner2_pwd_client.post(
                f"/api/v1/staff/{owner1_id}/deactivate", headers=CSRF_HEADERS
            )
            assert e1_strip_guard.status_code == 400
            assert e1_strip_guard.json()["code"] == "LAST_ACTIVE_OWNER_PROTECTED"
            await owner2_pwd_client.aclose()
        finally:
            await owner1_client.aclose()
            await admin_client.aclose()
    finally:
        await harness.close()


# 測試原因／保護點：驗證 Hybrid RBAC 個人權限差異覆寫（GRANT / DENY）於不重登情況下 0 秒即時生效，且寫入 STAFF_PERMISSIONS_UPDATED 稽核前後值，並確認 GET /auth/me 同步回傳個人基本擴充欄位。
# 開發文件出處：docs/prd/phase1_單一診所上線/done/01_診所底座與帳號權限/dev/pending/03_診所設定權限微調與員工管理/開發文件.md §既有 API 擴充、§測試與驗收條件 #3（對齊 01_03/D-07、D-08）
async def test_hybrid_rbac_zero_second_overrides_and_profile_extension_e2e() -> None:
    harness = await create_auth_integration_harness()
    try:
        await harness.create_clinic_staff(
            email="owner@clinic.tw",
            display_name="王院長",
            roles=[ClinicRole.CLINIC_OWNER],
            password="OwnerPassword123!",
        )
        reception_id = await harness.create_clinic_staff(
            email="desk@clinic.tw",
            display_name="吳櫃檯",
            roles=[ClinicRole.RECEPTIONIST],
            password="DeskPassword123!",
        )
        admin_id = await harness.create_clinic_staff(
            email="admin@clinic.tw",
            display_name="林主管",
            roles=[ClinicRole.ADMIN],
            password="AdminPassword123!",
        )

        owner_client = await _login_client(harness, "owner@clinic.tw", "OwnerPassword123!")
        desk_client = await _login_client(harness, "desk@clinic.tw", "DeskPassword123!")
        admin_client = await _login_client(harness, "admin@clinic.tw", "AdminPassword123!")

        try:
            # 1. 權限目錄 API 回傳全部 25 項權限（02_01 新增 ALLERGY_READ）與 6 角色預設映射
            catalog_resp = await owner_client.get("/api/v1/staff/permission-catalog")
            assert catalog_resp.status_code == 200
            assert len(catalog_resp.json()["permissions"]) == 25
            assert len(catalog_resp.json()["roleDefaults"]) == 6

            # 2. 覆寫前：櫃檯不可讀 /clinic/profile（403），Admin 可讀 /staff（200）
            assert (await desk_client.get("/api/v1/clinic/profile")).status_code == 403
            assert (await admin_client.get("/api/v1/staff")).status_code == 200

            # 3. 負責人為櫃檯 GRANT CLINIC_PROFILE_READ 並寫入個人職稱／員工編號
            grant_resp = await owner_client.patch(
                f"/api/v1/staff/{reception_id}",
                json={
                    "displayName": "吳櫃檯",
                    "email": "desk@clinic.tw",
                    "roles": ["RECEPTIONIST"],
                    "jobTitle": "資深櫃檯組長",
                    "employeeCode": "EMP-0099",
                    "phone": "0988-123-456",
                    "permissionOverrides": [
                        {"permission": "CLINIC_PROFILE_READ", "effect": "GRANT"}
                    ],
                },
                headers=CSRF_HEADERS,
            )
            assert grant_resp.status_code == 200
            assert "CLINIC_PROFILE_READ" in grant_resp.json()["effectivePermissions"]

            # 櫃檯不重登立即打 /clinic/profile（0 秒生效 200）與 /auth/me（含個人基本擴充欄位）
            assert (await desk_client.get("/api/v1/clinic/profile")).status_code == 200
            me_body = (await desk_client.get("/api/v1/auth/me")).json()
            assert "CLINIC_PROFILE_READ" in me_body["permissions"]
            assert me_body["jobTitle"] == "資深櫃檯組長"
            assert me_body["employeeCode"] == "EMP-0099"
            assert me_body["phone"] == "0988-123-456"

            # 4. 負責人對 Admin DENY STAFF_MANAGE_GENERAL → Admin 不重登立即被擋 403（DENY 壓過角色預設）
            deny_resp = await owner_client.patch(
                f"/api/v1/staff/{admin_id}",
                json={
                    "displayName": "林主管",
                    "email": "admin@clinic.tw",
                    "roles": ["ADMIN"],
                    "permissionOverrides": [
                        {"permission": "STAFF_MANAGE_GENERAL", "effect": "DENY"}
                    ],
                },
                headers=CSRF_HEADERS,
            )
            assert deny_resp.status_code == 200
            assert "STAFF_MANAGE_GENERAL" not in deny_resp.json()["effectivePermissions"]
            assert (await admin_client.get("/api/v1/staff")).status_code == 403

            # 5. 稽核紀錄完整留下 STAFF_PERMISSIONS_UPDATED 前後值
            perm_audit = await owner_client.get(
                "/api/v1/audit-logs",
                params={"eventType": "STAFF_PERMISSIONS_UPDATED"},
            )
            assert perm_audit.status_code == 200
            assert perm_audit.json()["total"] == 2
        finally:
            await owner_client.aclose()
            await desk_client.aclose()
            await admin_client.aclose()
    finally:
        await harness.close()
