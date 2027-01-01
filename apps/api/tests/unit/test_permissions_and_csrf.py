from httpx import ASGITransport, AsyncClient

from medhub_api.common.enums.account_scope import AccountScope
from medhub_api.common.enums.clinic_role import ClinicRole
from medhub_api.common.security.permissions import (
    CLINIC_PERMISSIONS,
    OWNER_CRITICAL_PERMISSIONS,
    Permission,
    PermissionCatalog,
    PermissionGroup,
    PermissionOverrideEffect,
    PermissionResolver,
)
from tests.conftest import build_test_app


# 測試原因／保護點：確保 Hybrid RBAC 權限解析器正確計算單角色、一人多角色聯集、個人 GRANT 加開與 DENY 覆蓋（DENY 永壓過角色預設與 GRANT），且平台層嚴格零重疊、不受診所覆寫影響。
# 開發文件出處：docs/prd/phase1_單一診所上線/done/01_診所底座與帳號權限/dev/pending/03_診所設定權限微調與員工管理/開發文件.md §資料模型 #5、§測試與驗收條件 #3
def test_permission_resolver_union_overrides_and_scope_isolation() -> None:
    # 1. 平台層嚴格零重疊，且完全不受診所層 GRANT/DENY 覆寫影響
    platform_perms = PermissionResolver.resolve(
        AccountScope.PLATFORM,
        [ClinicRole.CLINIC_OWNER],
        overrides=[
            (Permission.PATIENT_READ, PermissionOverrideEffect.GRANT),
            (Permission.PLATFORM_OWNER_MANAGE, PermissionOverrideEffect.DENY),
        ],
    )
    owner_perms = PermissionResolver.resolve(AccountScope.CLINIC, [ClinicRole.CLINIC_OWNER])
    admin_perms = PermissionResolver.resolve(AccountScope.CLINIC, [ClinicRole.ADMIN])
    doctor_perms = PermissionResolver.resolve(AccountScope.CLINIC, [ClinicRole.DOCTOR])
    doctor_admin_perms = PermissionResolver.resolve(
        AccountScope.CLINIC, [ClinicRole.DOCTOR, ClinicRole.ADMIN]
    )
    nurse_perms = PermissionResolver.resolve(AccountScope.CLINIC, [ClinicRole.NURSE])

    assert platform_perms == {
        Permission.PLATFORM_OWNER_MANAGE,
        Permission.PLATFORM_OWNER_RESCUE,
    }
    assert platform_perms.isdisjoint(owner_perms)
    assert Permission.AUDIT_READ_ALL in owner_perms
    assert Permission.AUDIT_READ_STAFF in admin_perms
    assert Permission.AUDIT_READ_ALL not in admin_perms
    assert Permission.CLINIC_POLICY_MANAGE not in admin_perms
    assert OWNER_CRITICAL_PERMISSIONS.issubset(owner_perms)

    # 2. 多角色預設權限取聯集（醫師＋管理員同時涵蓋看診與行政權限；護理師具臨床與醫囑執行權限）
    assert doctor_admin_perms == (doctor_perms | admin_perms)
    assert Permission.ENCOUNTER_WRITE in doctor_perms
    assert Permission.ORDER_EXECUTION_OPERATE in nurse_perms
    assert Permission.ENCOUNTER_WRITE not in admin_perms

    # 3. 個人 GRANT 可額外開啟非預設權限；DENY 永遠壓過角色預設與同鍵 GRANT
    reception_with_overrides = PermissionResolver.resolve(
        AccountScope.CLINIC,
        [ClinicRole.RECEPTIONIST],
        overrides=[
            (Permission.CLINIC_PROFILE_READ, PermissionOverrideEffect.GRANT),
            (Permission.QUEUE_MANAGE, PermissionOverrideEffect.DENY),
            (Permission.PATIENT_MANAGE, PermissionOverrideEffect.GRANT),
            (Permission.PATIENT_MANAGE, PermissionOverrideEffect.DENY),
            (Permission.PLATFORM_OWNER_MANAGE, PermissionOverrideEffect.GRANT),
        ],
    )
    assert Permission.CLINIC_PROFILE_READ in reception_with_overrides
    assert Permission.QUEUE_MANAGE not in reception_with_overrides
    assert Permission.PATIENT_MANAGE not in reception_with_overrides
    assert Permission.PLATFORM_OWNER_MANAGE not in reception_with_overrides


# 測試原因／保護點：鎖定後端單一權威 PermissionCatalog 涵蓋大 Phase 1 五大模組共 25 項細粒度診所權限（含 02_01 新增 ALLERGY_READ 且 CLINICAL_BACKGROUND_EDIT／ALLERGY_EDIT 升為 1.2）、4 項最高敏感鎖定與 5 項法定醫事職責標記，避免前後端權限目錄缺漏漂移。
# 開發文件出處：docs/prd/phase1_單一診所上線/done/02_掛號與候診/dev/pending/01_後台政策欄位擴充與病人臨床主檔/開發文件.md §目標與範圍 #2、§測試與驗收條件 #3（對齊 02_01/D-07）
def test_permission_catalog_completeness_and_metadata() -> None:
    entries = PermissionCatalog.list_entries()
    assert len(entries) == 25
    assert len(CLINIC_PERMISSIONS) == 25

    by_code = {entry.code: entry for entry in entries}
    assert by_code[Permission.ALLERGY_READ].implemented_in == "1.2"
    assert set(by_code[Permission.ALLERGY_READ].default_roles) == {
        ClinicRole.DOCTOR,
        ClinicRole.NURSE,
        ClinicRole.PHARMACIST,
    }
    assert by_code[Permission.CLINICAL_BACKGROUND_EDIT].implemented_in == "1.2"
    assert by_code[Permission.ALLERGY_EDIT].implemented_in == "1.2"

    # 驗證負責人 GRANT: ALLERGY_READ 給櫃檯人員後僅獲得唯讀檢視能力、仍不具 ALLERGY_EDIT
    reception_granted_allergy_read = PermissionResolver.resolve(
        AccountScope.CLINIC,
        [ClinicRole.RECEPTIONIST],
        overrides=[(Permission.ALLERGY_READ, PermissionOverrideEffect.GRANT)],
    )
    assert Permission.ALLERGY_READ in reception_granted_allergy_read
    assert Permission.ALLERGY_EDIT not in reception_granted_allergy_read

    groups = {entry.group for entry in entries}
    assert groups == {
        PermissionGroup.CLINIC_ADMIN,
        PermissionGroup.REGISTRATION,
        PermissionGroup.ENCOUNTER,
        PermissionGroup.ORDER,
        PermissionGroup.PHARMACY,
    }

    owner_restricted = {entry.code for entry in entries if entry.is_owner_restricted}
    assert owner_restricted == OWNER_CRITICAL_PERMISSIONS

    statutory = {entry.code for entry in entries if entry.is_statutory_clinical}
    assert statutory == {
        Permission.ENCOUNTER_WRITE,
        Permission.ORDER_CREATE,
        Permission.ORDER_EXECUTION_OPERATE,
        Permission.PRESCRIPTION_CREATE,
        Permission.PRESCRIPTION_DISPENSE,
    }

    role_defaults = PermissionCatalog.get_role_defaults_map()
    assert set(role_defaults.keys()) == set(ClinicRole)
    assert not PermissionCatalog.is_clinic_permission(Permission.PLATFORM_OWNER_MANAGE)
    assert PermissionCatalog.is_clinic_permission(Permission.CLINIC_PROFILE_MANAGE)


# 測試原因／保護點：確保 CsrfHeaderMiddleware 強制阻擋缺少或錯誤 X-Requested-With: MedHub 的非 GET 寫入請求（回 403 CSRF_HEADER_MISSING），同時放行安全 GET 請求。
# 開發文件出處：docs/prd/phase1_單一診所上線/done/01_診所底座與帳號權限/dev/done/02_身分認證權限與安全稽核/開發文件.md §架構與模組設計 #5、§測試與驗收條件 #2.2
async def test_csrf_header_middleware_blocks_missing_and_allows_get() -> None:
    app = build_test_app()

    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://testserver",
    ) as client:
        # 1. GET 安全方法不要求 X-Requested-With
        get_resp = await client.get("/api/v1/health")
        assert get_resp.status_code == 200

        # 2. POST 寫入方法未帶 X-Requested-With 必擋回 403 CSRF_HEADER_MISSING
        missing_resp = await client.post(
            "/api/v1/auth/login/password",
            json={"email": "owner@clinic.tw", "password": "secret"},
        )
        assert missing_resp.status_code == 403
        missing_body = missing_resp.json()
        assert missing_body["code"] == "CSRF_HEADER_MISSING"
        assert missing_body["messageKey"] == "errors.auth.csrfHeaderMissing"
        assert missing_resp.headers["x-trace-id"] == missing_body["traceId"]

        # 3. PATCH 帶錯值亦須阻擋
        wrong_resp = await client.patch(
            "/api/v1/me/locale",
            json={"locale": "en"},
            headers={"X-Requested-With": "XMLHttpRequest"},
        )
        assert wrong_resp.status_code == 403
        assert wrong_resp.json()["code"] == "CSRF_HEADER_MISSING"
