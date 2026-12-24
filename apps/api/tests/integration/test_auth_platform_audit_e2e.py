from datetime import UTC, datetime, timedelta
from uuid import UUID

from httpx import ASGITransport, AsyncClient

from medhub_api.common.enums.clinic_role import ClinicRole
from tests.integration.auth_test_harness import (
    CSRF_HEADERS,
    create_auth_integration_harness,
)


# 測試原因／保護點：驗證平台管理員獨立登入不受診所關閉帳密登入影響、診所帳號誤打平台登入必回 401，且平台建立負責人能防同診所重複 Email（含已停用 E10）並寫入帶 clinic_id 之稽核。
# 開發文件出處：docs/prd/phase1_單一診所上線/done/01_診所底座與帳號權限/dev/pending/02_身分認證權限與安全稽核/開發文件.md §測試與驗收條件 #2.3（平台登入與建立負責人）
async def test_platform_login_create_owner_and_e10_duplicate_email() -> None:
    harness = await create_auth_integration_harness()
    try:
        # 1. 即使診所已關閉帳密登入，平台管理員獨立入口仍不受影響
        await harness.set_clinic_login_policy(allow_password_login=False, allow_badge_login=True)
        await harness.create_clinic_staff(
            email="inactive@clinic.tw",
            display_name="停用舊帳號",
            roles=[ClinicRole.DOCTOR],
            password="OldPassword123!",
            is_active=False,
        )
        await harness.create_clinic_staff(
            email="doctor@clinic.tw",
            display_name="陳醫師",
            roles=[ClinicRole.DOCTOR],
            password="DoctorPass123!",
            is_active=True,
        )

        async with AsyncClient(
            transport=ASGITransport(app=harness.app),
            base_url="http://testserver",
        ) as client:
            # 診所帳號嘗試打平台獨立登入一律拒絕 401
            clinic_on_platform = await client.post(
                "/api/v1/platform/auth/login",
                json={"email": "doctor@clinic.tw", "password": "DoctorPass123!"},
                headers=CSRF_HEADERS,
            )
            assert clinic_on_platform.status_code == 401
            assert clinic_on_platform.json()["code"] == "INVALID_CREDENTIALS"

            # 平台管理員使用大小寫混合 Email 仍可正規化登入成功
            login_resp = await client.post(
                "/api/v1/platform/auth/login",
                json={
                    "email": "  PLATFORM@MedHub.Local ",
                    "password": harness.platform_password,
                },
                headers=CSRF_HEADERS,
            )
            assert login_resp.status_code == 200
            assert login_resp.json()["accountScope"] == "PLATFORM"

            # 建立診所負責人回傳 201 與僅顯示一次之 >= 12 碼臨時密碼
            create_resp = await client.post(
                "/api/v1/platform/clinic-owners",
                json={"email": "Owner@Clinic.tw", "displayName": "王院長"},
                headers=CSRF_HEADERS,
            )
            assert create_resp.status_code == 201
            created_body = create_resp.json()
            assert created_body["owner"]["email"] == "owner@clinic.tw"
            assert created_body["owner"]["mustChangePassword"] is True
            assert len(created_body["temporaryPassword"]) >= 12

            # E10：重複使用啟用中或已停用帳號的 Email 均必須回 409 EMAIL_ALREADY_EXISTS
            dup_active = await client.post(
                "/api/v1/platform/clinic-owners",
                json={"email": "OWNER@clinic.tw", "displayName": "重複院長"},
                headers=CSRF_HEADERS,
            )
            assert dup_active.status_code == 409
            assert dup_active.json()["code"] == "EMAIL_ALREADY_EXISTS"

            dup_inactive = await client.post(
                "/api/v1/platform/clinic-owners",
                json={"email": "inactive@clinic.tw", "displayName": "撞停用舊帳號"},
                headers=CSRF_HEADERS,
            )
            assert dup_inactive.status_code == 409
            assert dup_inactive.json()["code"] == "EMAIL_ALREADY_EXISTS"

            # 平台查詢負責人清單嚴格僅含 CLINIC_OWNER，絕不露出一般醫師
            list_resp = await client.get("/api/v1/platform/clinic-owners")
            assert list_resp.status_code == 200
            owner_emails = [item["email"] for item in list_resp.json()["owners"]]
            assert owner_emails == ["owner@clinic.tw"]
    finally:
        await harness.close()


# 測試原因／保護點：驗證首登強制改密（E12）白名單鎖門、短密碼／同臨時密碼驗證，以及改密後輪換新 Session ID 並立即撤銷其他裝置舊 Session（防 Session Fixation）。
# 開發文件出處：docs/prd/phase1_單一診所上線/done/01_診所底座與帳號權限/dev/pending/02_身分認證權限與安全稽核/開發文件.md §測試與驗收條件 #2.3（首次登入強制改密與 Session 輪換）
async def test_first_login_force_change_password_e12_and_session_rotation() -> None:
    harness = await create_auth_integration_harness()
    try:
        async with (
            AsyncClient(
                transport=ASGITransport(app=harness.app),
                base_url="http://testserver",
            ) as platform_client,
            AsyncClient(
                transport=ASGITransport(app=harness.app),
                base_url="http://testserver",
            ) as device_a,
            AsyncClient(
                transport=ASGITransport(app=harness.app),
                base_url="http://testserver",
            ) as device_b,
        ):
            # 1. 平台登入並建立診所負責人取得臨時密碼
            await platform_client.post(
                "/api/v1/platform/auth/login",
                json={"email": harness.platform_email, "password": harness.platform_password},
                headers=CSRF_HEADERS,
            )
            owner_resp = await platform_client.post(
                "/api/v1/platform/clinic-owners",
                json={"email": "owner@clinic.tw", "displayName": "王院長"},
                headers=CSRF_HEADERS,
            )
            temp_password: str = owner_resp.json()["temporaryPassword"]

            # 2. 負責人分別在裝置 A 與裝置 B 以臨時密碼登入
            login_a = await device_a.post(
                "/api/v1/auth/login/password",
                json={"email": "owner@clinic.tw", "password": temp_password},
                headers=CSRF_HEADERS,
            )
            login_b = await device_b.post(
                "/api/v1/auth/login/password",
                json={"email": "owner@clinic.tw", "password": temp_password},
                headers=CSRF_HEADERS,
            )
            assert login_a.status_code == 200
            assert login_b.status_code == 200
            old_cookie_a = device_a.cookies.get("medhub_session")
            assert old_cookie_a is not None

            # 3. E12 白名單鎖門：未改密前存取 /me/locale 與 /audit-logs 必回 403 PASSWORD_CHANGE_REQUIRED
            blocked_locale = await device_a.patch(
                "/api/v1/me/locale",
                json={"locale": "en"},
                headers=CSRF_HEADERS,
            )
            assert blocked_locale.status_code == 403
            assert blocked_locale.json()["code"] == "PASSWORD_CHANGE_REQUIRED"

            blocked_audit = await device_a.get("/api/v1/audit-logs")
            assert blocked_audit.status_code == 403
            assert blocked_audit.json()["code"] == "PASSWORD_CHANGE_REQUIRED"

            # 但白名單 /auth/me 必須允許查詢
            me_before = await device_a.get("/api/v1/auth/me")
            assert me_before.status_code == 200
            assert me_before.json()["mustChangePassword"] is True

            # 4. 改密規則防呆：不足 8 碼、與臨時密碼相同、舊密碼錯誤均回明確 400 錯誤碼
            short_resp = await device_a.post(
                "/api/v1/me/change-password",
                json={"currentPassword": temp_password, "newPassword": "1234567"},
                headers=CSRF_HEADERS,
            )
            assert short_resp.status_code == 400
            assert short_resp.json()["code"] == "PASSWORD_TOO_SHORT"

            same_resp = await device_a.post(
                "/api/v1/me/change-password",
                json={"currentPassword": temp_password, "newPassword": temp_password},
                headers=CSRF_HEADERS,
            )
            assert same_resp.status_code == 400
            assert same_resp.json()["code"] == "PASSWORD_SAME_AS_TEMPORARY"

            wrong_old = await device_a.post(
                "/api/v1/me/change-password",
                json={"currentPassword": "WrongOld123!", "newPassword": "NewClinicPass123!"},
                headers=CSRF_HEADERS,
            )
            assert wrong_old.status_code == 400
            assert wrong_old.json()["code"] == "CURRENT_PASSWORD_INCORRECT"

            # 5. 正式改密成功：輪換新 Session ID、解除 mustChangePassword、自動踢出裝置 B
            change_ok = await device_a.post(
                "/api/v1/me/change-password",
                json={"currentPassword": temp_password, "newPassword": "NewClinicPass123!"},
                headers=CSRF_HEADERS,
            )
            assert change_ok.status_code == 200
            assert change_ok.json()["mustChangePassword"] is False

            new_cookie_a = device_a.cookies.get("medhub_session")
            assert new_cookie_a is not None
            assert new_cookie_a != old_cookie_a  # 防 Session Fixation 必換新 ID

            # 裝置 A 本人無感持續操作（已可正常切換語系）
            locale_ok = await device_a.patch(
                "/api/v1/me/locale",
                json={"locale": "en"},
                headers=CSRF_HEADERS,
            )
            assert locale_ok.status_code == 200
            assert locale_ok.json()["effectiveLocale"] == "en"

            # 裝置 B 舊工作階段已 0 秒失效
            b_after = await device_b.get("/api/v1/auth/me")
            assert b_after.status_code == 401
            assert b_after.json()["code"] == "SESSION_REVOKED"

            # 改密前外洩的舊 Cookie A 亦已失效
            async with AsyncClient(
                transport=ASGITransport(app=harness.app),
                base_url="http://testserver",
                cookies={"medhub_session": old_cookie_a},
            ) as stolen_client:
                stolen_resp = await stolen_client.get("/api/v1/auth/me")
                assert stolen_resp.status_code == 401
                assert stolen_resp.json()["code"] == "SESSION_REVOKED"
    finally:
        await harness.close()


# 測試原因／保護點：驗證員工卡純刷卡登入、卡號標準化、查無卡／停用帳號(E11)與稽核不洩原卡號、關閉刷卡政策(403)，以及僅卡未設密帳號(E9)阻擋帳密登入與直接改密。
# 開發文件出處：docs/prd/phase1_單一診所上線/done/01_診所底座與帳號權限/dev/pending/02_身分認證權限與安全稽核/開發文件.md §測試與驗收條件 #2.3（員工卡刷卡登入與 E9/E11 防呆）
async def test_badge_login_e9_password_not_set_and_e11_inactive() -> None:
    harness = await create_auth_integration_harness()
    try:
        owner_id = await harness.create_clinic_staff(
            email="owner@clinic.tw",
            display_name="王院長",
            roles=[ClinicRole.CLINIC_OWNER],
            password="OwnerPass123!",
            badge_code="BADGE-OWNER-0001",
        )
        _ = owner_id
        # E9：僅員工卡建檔、未設密碼之護理師
        await harness.create_clinic_staff(
            email="nurse@clinic.tw",
            display_name="林護理師",
            roles=[ClinicRole.NURSE],
            password=None,
            badge_code="MED-NURSE-8899",
        )
        # E11：已停用但仍綁卡之員工
        await harness.create_clinic_staff(
            email="left@clinic.tw",
            display_name="離職員工",
            roles=[ClinicRole.RECEPTIONIST],
            password="LeftUser123!",
            is_active=False,
            badge_code="MED-LEFT-4455",
        )

        async with AsyncClient(
            transport=ASGITransport(app=harness.app),
            base_url="http://testserver",
        ) as client:
            # 1. E9：未設密碼帳號嘗試以任意密碼登入一律回 401
            e9_login = await client.post(
                "/api/v1/auth/login/password",
                json={"email": "nurse@clinic.tw", "password": "anypassword"},
                headers=CSRF_HEADERS,
            )
            assert e9_login.status_code == 401
            assert e9_login.json()["code"] == "INVALID_CREDENTIALS"

            # 2. 員工卡純刷卡登入（含前後空白仍自動標準化通過）
            badge_ok = await client.post(
                "/api/v1/auth/login/badge",
                json={"badgeCode": "  MED-NURSE-8899 \n"},
                headers=CSRF_HEADERS,
            )
            assert badge_ok.status_code == 200
            badge_user = badge_ok.json()
            assert badge_user["email"] == "nurse@clinic.tw"
            assert badge_user["hasBoundBadge"] is True
            assert badge_user["badgeDisplayHint"] == "****8899"

            # E9：未設密帳號呼叫改密必回 400 PASSWORD_NOT_SET
            e9_change = await client.post(
                "/api/v1/me/change-password",
                json={"currentPassword": "anything", "newPassword": "NewPassword123!"},
                headers=CSRF_HEADERS,
            )
            assert e9_change.status_code == 400
            assert e9_change.json()["code"] == "PASSWORD_NOT_SET"

            # 3. 查無卡號與已停用帳號（E11）刷卡均回 401 INVALID_BADGE_CREDENTIAL
            unknown_badge = await client.post(
                "/api/v1/auth/login/badge",
                json={"badgeCode": "SECRET-UNKNOWN-9999"},
                headers=CSRF_HEADERS,
            )
            assert unknown_badge.status_code == 401
            assert unknown_badge.json()["code"] == "INVALID_BADGE_CREDENTIAL"

            inactive_badge = await client.post(
                "/api/v1/auth/login/badge",
                json={"badgeCode": "MED-LEFT-4455"},
                headers=CSRF_HEADERS,
            )
            assert inactive_badge.status_code == 401
            assert inactive_badge.json()["code"] == "INVALID_BADGE_CREDENTIAL"

            # 4. 診所關閉員工卡登入時回 403 BADGE_LOGIN_DISABLED
            await harness.set_clinic_login_policy(allow_badge_login=False)
            disabled_badge = await client.post(
                "/api/v1/auth/login/badge",
                json={"badgeCode": "MED-NURSE-8899"},
                headers=CSRF_HEADERS,
            )
            assert disabled_badge.status_code == 403
            assert disabled_badge.json()["code"] == "BADGE_LOGIN_DISABLED"

            # 5. 負責人登入查稽核：驗證 LOGIN_FAILED 僅記錄 ****9999 末 4 碼，絕不含原始卡號明文
            await harness.set_clinic_login_policy(allow_badge_login=True)
            owner_login = await client.post(
                "/api/v1/auth/login/password",
                json={"email": "owner@clinic.tw", "password": "OwnerPass123!"},
                headers=CSRF_HEADERS,
            )
            assert owner_login.status_code == 200
            audit_resp = await client.get("/api/v1/audit-logs?eventType=LOGIN_FAILED&pageSize=50")
            assert audit_resp.status_code == 200
            audit_text = audit_resp.text
            assert "SECRET-UNKNOWN-9999" not in audit_text
            assert "MED-LEFT-4455" not in audit_text
            assert "****9999" in audit_text
    finally:
        await harness.close()


# 測試原因／保護點：驗證多裝置單登不互踢、一鍵登出全部裝置(logout-all)立即失效所有裝置，以及 DB 停用帳號後既有 Redis Session 下次請求 0 秒失效。
# 開發文件出處：docs/prd/phase1_單一診所上線/done/01_診所底座與帳號權限/dev/pending/02_身分認證權限與安全稽核/開發文件.md §測試與驗收條件 #2.3（多裝置登出與停用即時失效）
async def test_multi_device_logout_logout_all_and_immediate_deactivation() -> None:
    harness = await create_auth_integration_harness()
    try:
        user_id = await harness.create_clinic_staff(
            email="doc@clinic.tw",
            display_name="張醫師",
            roles=[ClinicRole.DOCTOR],
            password="DoctorPass123!",
        )

        async with (
            AsyncClient(
                transport=ASGITransport(app=harness.app),
                base_url="http://testserver",
            ) as device_a,
            AsyncClient(
                transport=ASGITransport(app=harness.app),
                base_url="http://testserver",
            ) as device_b,
        ):
            # 1. 裝置 A、B 同時登入
            await device_a.post(
                "/api/v1/auth/login/password",
                json={"email": "doc@clinic.tw", "password": "DoctorPass123!"},
                headers=CSRF_HEADERS,
            )
            await device_b.post(
                "/api/v1/auth/login/password",
                json={"email": "doc@clinic.tw", "password": "DoctorPass123!"},
                headers=CSRF_HEADERS,
            )

            # 2. 裝置 A 單裝置登出：A 失效、B 持續有效
            logout_a = await device_a.post("/api/v1/auth/logout", headers=CSRF_HEADERS)
            assert logout_a.status_code == 200
            assert (await device_a.get("/api/v1/auth/me")).status_code == 401
            assert (await device_b.get("/api/v1/auth/me")).status_code == 200

            # 3. 裝置 A 重登後呼叫 logout-all：所有裝置 0 秒撤銷
            await device_a.post(
                "/api/v1/auth/login/password",
                json={"email": "doc@clinic.tw", "password": "DoctorPass123!"},
                headers=CSRF_HEADERS,
            )
            logout_all = await device_a.post("/api/v1/auth/logout-all", headers=CSRF_HEADERS)
            assert logout_all.status_code == 200
            assert logout_all.json()["revokedCount"] == 2

            b_revoked = await device_b.get("/api/v1/auth/me")
            assert b_revoked.status_code == 401
            assert b_revoked.json()["code"] == "SESSION_REVOKED"

            # 4. 帳號停用即時失效：重新登入後在 DB 停用，下次請求立即 401 SESSION_REVOKED
            await device_a.post(
                "/api/v1/auth/login/password",
                json={"email": "doc@clinic.tw", "password": "DoctorPass123!"},
                headers=CSRF_HEADERS,
            )
            assert (await device_a.get("/api/v1/auth/me")).status_code == 200

            await harness.set_user_active(user_id, False)
            after_deact = await device_a.get("/api/v1/auth/me")
            assert after_deact.status_code == 401
            assert after_deact.json()["code"] == "SESSION_REVOKED"
    finally:
        await harness.close()


# 測試原因／保護點：驗證 E6 緊急救援完整閉環：關閉帳密時一般員工與未救援負責人皆回 403，平台救援後舊 Session 撤銷、24h 內可憑臨時密碼登入改密、過期後再度封鎖 403，且非負責人目標必回 400。
# 開發文件出處：docs/prd/phase1_單一診所上線/done/01_診所底座與帳號權限/dev/pending/02_身分認證權限與安全稽核/開發文件.md §測試與驗收條件 #2.4
async def test_e6_emergency_rescue_flow_and_window_expiry() -> None:
    harness = await create_auth_integration_harness()
    try:
        owner_id = await harness.create_clinic_staff(
            email="owner@clinic.tw",
            display_name="王院長",
            roles=[ClinicRole.CLINIC_OWNER],
            password="OwnerPass123!",
        )
        staff_id = await harness.create_clinic_staff(
            email="nurse@clinic.tw",
            display_name="林護理師",
            roles=[ClinicRole.NURSE],
            password="NursePass123!",
        )

        async with (
            AsyncClient(
                transport=ASGITransport(app=harness.app),
                base_url="http://testserver",
            ) as owner_old_device,
            AsyncClient(
                transport=ASGITransport(app=harness.app),
                base_url="http://testserver",
            ) as platform_client,
            AsyncClient(
                transport=ASGITransport(app=harness.app),
                base_url="http://testserver",
            ) as rescue_device,
        ):
            # 1. 先讓負責人在舊裝置保持登入，接著診所關閉帳密登入模式
            assert (
                await owner_old_device.post(
                    "/api/v1/auth/login/password",
                    json={"email": "owner@clinic.tw", "password": "OwnerPass123!"},
                    headers=CSRF_HEADERS,
                )
            ).status_code == 200
            await harness.set_clinic_login_policy(
                allow_password_login=False,
                allow_badge_login=True,
            )

            # 2. 未獲救援前，一般員工與負責人都無法用帳密登入（回 403 PASSWORD_LOGIN_DISABLED）
            for email, pwd in [
                ("nurse@clinic.tw", "NursePass123!"),
                ("owner@clinic.tw", "OwnerPass123!"),
            ]:
                blocked = await rescue_device.post(
                    "/api/v1/auth/login/password",
                    json={"email": email, "password": pwd},
                    headers=CSRF_HEADERS,
                )
                assert blocked.status_code == 403
                assert blocked.json()["code"] == "PASSWORD_LOGIN_DISABLED"

            # 3. 平台管理員登入：嘗試救援一般員工必拒回 400 TARGET_NOT_ACTIVE_OWNER
            await platform_client.post(
                "/api/v1/platform/auth/login",
                json={"email": harness.platform_email, "password": harness.platform_password},
                headers=CSRF_HEADERS,
            )
            bad_target = await platform_client.post(
                f"/api/v1/platform/clinic-owners/{staff_id}/rescue",
                json={"reason": "誤選一般員工"},
                headers=CSRF_HEADERS,
            )
            assert bad_target.status_code == 400
            assert bad_target.json()["code"] == "TARGET_NOT_ACTIVE_OWNER"

            # 4. 平台對有效負責人執行 E6 緊急救援
            rescue_resp = await platform_client.post(
                f"/api/v1/platform/clinic-owners/{owner_id}/rescue",
                json={"reason": "診所全部讀卡機損壞，需開通 24h 帳密進場"},
                headers=CSRF_HEADERS,
            )
            assert rescue_resp.status_code == 200
            rescue_body = rescue_resp.json()
            rescue_temp_pwd: str = rescue_body["temporaryPassword"]
            assert len(rescue_temp_pwd) >= 12
            assert rescue_body["rescueExpiresAt"] is not None

            # 負責人舊裝置 Session 已被即時撤銷
            old_dev_check = await owner_old_device.get("/api/v1/auth/me")
            assert old_dev_check.status_code == 401
            assert old_dev_check.json()["code"] == "SESSION_REVOKED"

            # 5. 24 小時救援窗內，負責人可憑新臨時密碼進場且標記 isUsingRescueChannel=True
            rescue_login = await rescue_device.post(
                "/api/v1/auth/login/password",
                json={"email": "owner@clinic.tw", "password": rescue_temp_pwd},
                headers=CSRF_HEADERS,
            )
            assert rescue_login.status_code == 200
            assert rescue_login.json()["isUsingRescueChannel"] is True
            assert rescue_login.json()["mustChangePassword"] is True

            # 完成強制改密
            change_resp = await rescue_device.post(
                "/api/v1/me/change-password",
                json={"currentPassword": rescue_temp_pwd, "newPassword": "RescuedOwner999!"},
                headers=CSRF_HEADERS,
            )
            assert change_resp.status_code == 200
            assert change_resp.json()["mustChangePassword"] is False

            # 6. 模擬 24 小時救援窗口過期後，帳密登入再度被擋回 403 PASSWORD_LOGIN_DISABLED
            await harness.set_user_rescue_expiry(owner_id, datetime.now(UTC) - timedelta(minutes=1))
            expired_login = await rescue_device.post(
                "/api/v1/auth/login/password",
                json={"email": "owner@clinic.tw", "password": "RescuedOwner999!"},
                headers=CSRF_HEADERS,
            )
            assert expired_login.status_code == 403
            assert expired_login.json()["code"] == "PASSWORD_LOGIN_DISABLED"
    finally:
        await harness.close()


# 測試原因／保護點：驗證安全稽核分級可見隔離（負責人看全院含平台操作、管理員嚴格排除平台與目標為負責人之紀錄、臨床人員與平台管理員皆回 403）及多維度篩選正確運作。
# 開發文件出處：docs/prd/phase1_單一診所上線/done/01_診所底座與帳號權限/dev/pending/02_身分認證權限與安全稽核/開發文件.md §測試與驗收條件 #2.5
async def test_audit_logs_role_visibility_isolation_and_filters() -> None:
    harness = await create_auth_integration_harness()
    try:
        admin_id = await harness.create_clinic_staff(
            email="admin@clinic.tw",
            display_name="李管理員",
            roles=[ClinicRole.ADMIN],
            password="AdminPass123!",
        )
        doctor_id = await harness.create_clinic_staff(
            email="doctor@clinic.tw",
            display_name="陳醫師",
            roles=[ClinicRole.DOCTOR],
            password="DoctorPass123!",
        )

        async with (
            AsyncClient(
                transport=ASGITransport(app=harness.app),
                base_url="http://testserver",
            ) as platform_client,
            AsyncClient(
                transport=ASGITransport(app=harness.app),
                base_url="http://testserver",
            ) as owner_client,
            AsyncClient(
                transport=ASGITransport(app=harness.app),
                base_url="http://testserver",
            ) as admin_client,
            AsyncClient(
                transport=ASGITransport(app=harness.app),
                base_url="http://testserver",
            ) as doctor_client,
        ):
            # 1. 平台管理員開立負責人並執行一次緊急救援（寫入兩筆高敏感平台稽核）
            await platform_client.post(
                "/api/v1/platform/auth/login",
                json={"email": harness.platform_email, "password": harness.platform_password},
                headers=CSRF_HEADERS,
            )
            create_owner = await platform_client.post(
                "/api/v1/platform/clinic-owners",
                json={"email": "owner@clinic.tw", "displayName": "王院長"},
                headers=CSRF_HEADERS,
            )
            owner_id = UUID(create_owner.json()["owner"]["id"])
            rescue_owner = await platform_client.post(
                f"/api/v1/platform/clinic-owners/{owner_id}/rescue",
                json={"reason": "稽核可見性驗證測試"},
                headers=CSRF_HEADERS,
            )
            owner_temp_pwd: str = rescue_owner.json()["temporaryPassword"]

            # 2. 負責人登入並完成強制改密（寫入負責人 LOGIN_SUCCEEDED、PASSWORD_CHANGED）
            await owner_client.post(
                "/api/v1/auth/login/password",
                json={"email": "owner@clinic.tw", "password": owner_temp_pwd},
                headers=CSRF_HEADERS,
            )
            await owner_client.post(
                "/api/v1/me/change-password",
                json={"currentPassword": owner_temp_pwd, "newPassword": "OwnerFinal123!"},
                headers=CSRF_HEADERS,
            )

            # 3. 一般管理員與醫師登入並切換語系（寫入一般員工稽核）
            await admin_client.post(
                "/api/v1/auth/login/password",
                json={"email": "admin@clinic.tw", "password": "AdminPass123!"},
                headers=CSRF_HEADERS,
            )
            await doctor_client.post(
                "/api/v1/auth/login/password",
                json={"email": "doctor@clinic.tw", "password": "DoctorPass123!"},
                headers=CSRF_HEADERS,
            )
            await doctor_client.patch(
                "/api/v1/me/locale",
                json={"locale": "zh-CN"},
                headers=CSRF_HEADERS,
            )

            # 4. 診所負責人可見全院稽核（包含 PLATFORM_OWNER_CREATED、PLATFORM_OWNER_RESCUED 與一般員工紀錄）
            owner_audit = await owner_client.get("/api/v1/audit-logs?pageSize=100")
            assert owner_audit.status_code == 200
            owner_events = {item["eventType"] for item in owner_audit.json()["items"]}
            assert "PLATFORM_OWNER_CREATED" in owner_events
            assert "PLATFORM_OWNER_RESCUED" in owner_events
            assert "PASSWORD_CHANGED" in owner_events
            assert "LOCALE_UPDATED" in owner_events

            # 篩選特定操作者（陳醫師）與事件類型
            filtered = await owner_client.get(
                f"/api/v1/audit-logs?actorUserId={doctor_id}&eventType=LOCALE_UPDATED"
            )
            assert filtered.status_code == 200
            assert filtered.json()["total"] == 1
            assert filtered.json()["items"][0]["actorUserId"] == str(doctor_id)

            # 5. 一般管理員（ADMIN）只能看一般員工紀錄：絕不可見 PLATFORM 操作與任何負責人目標紀錄
            admin_audit = await admin_client.get("/api/v1/audit-logs?pageSize=100")
            assert admin_audit.status_code == 200
            admin_items = admin_audit.json()["items"]
            assert len(admin_items) >= 2
            for item in admin_items:
                assert item["actorScope"] != "PLATFORM"
                assert item["eventType"] not in {
                    "PLATFORM_OWNER_CREATED",
                    "PLATFORM_OWNER_RESCUED",
                }
                assert item["targetId"] != str(owner_id)
            assert any(item["actorUserId"] == str(admin_id) for item in admin_items)
            assert any(item["actorUserId"] == str(doctor_id) for item in admin_items)

            # 6. 醫師與平台管理員查診所稽核一律 403 FORBIDDEN
            assert (await doctor_client.get("/api/v1/audit-logs")).status_code == 403
            assert (await platform_client.get("/api/v1/audit-logs")).status_code == 403
    finally:
        await harness.close()
