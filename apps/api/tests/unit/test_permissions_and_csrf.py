from httpx import ASGITransport, AsyncClient

from medhub_api.common.enums.account_scope import AccountScope
from medhub_api.common.enums.clinic_role import ClinicRole
from medhub_api.common.security.permissions import Permission, PermissionResolver
from tests.conftest import build_test_app


# 測試原因／保護點：確保語意化 PermissionResolver 正確解析單一角色、一人多角色聯集，且平台層與診所層權限嚴格零重疊。
# 開發文件出處：docs/prd/phase1_單一診所上線/done/01_診所底座與帳號權限/dev/pending/02_身分認證權限與安全稽核/開發文件.md §架構與模組設計 #3、§測試與驗收條件 #2.2
def test_permission_resolver_union_and_scope_isolation() -> None:
    platform_perms = PermissionResolver.resolve(AccountScope.PLATFORM, [ClinicRole.CLINIC_OWNER])
    owner_perms = PermissionResolver.resolve(AccountScope.CLINIC, [ClinicRole.CLINIC_OWNER])
    admin_perms = PermissionResolver.resolve(AccountScope.CLINIC, [ClinicRole.ADMIN])
    doctor_admin_perms = PermissionResolver.resolve(
        AccountScope.CLINIC, [ClinicRole.DOCTOR, ClinicRole.ADMIN]
    )
    nurse_perms = PermissionResolver.resolve(AccountScope.CLINIC, [ClinicRole.NURSE])

    # 平台層與診所層嚴格零交集
    assert platform_perms == {
        Permission.PLATFORM_OWNER_MANAGE,
        Permission.PLATFORM_OWNER_RESCUE,
    }
    assert platform_perms.isdisjoint(owner_perms)
    assert Permission.AUDIT_READ_ALL in owner_perms
    assert Permission.AUDIT_READ_STAFF in admin_perms
    assert Permission.AUDIT_READ_ALL not in admin_perms
    assert Permission.CLINIC_POLICY_MANAGE not in admin_perms

    # 多角色權限取聯集
    assert doctor_admin_perms == admin_perms
    assert nurse_perms == frozenset()


# 測試原因／保護點：確保 CsrfHeaderMiddleware 強制阻擋缺少或錯誤 X-Requested-With: MedHub 的非 GET 寫入請求（回 403 CSRF_HEADER_MISSING），同時放行安全 GET 請求。
# 開發文件出處：docs/prd/phase1_單一診所上線/done/01_診所底座與帳號權限/dev/pending/02_身分認證權限與安全稽核/開發文件.md §架構與模組設計 #5、§測試與驗收條件 #2.2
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
