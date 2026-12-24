from collections.abc import Iterable
from enum import StrEnum

from medhub_api.common.enums.account_scope import AccountScope
from medhub_api.common.enums.clinic_role import ClinicRole


class Permission(StrEnum):
    """第一層登入者語意化能力模型（對齊 01_02/D-06）。

    平台層權限與診所層權限嚴格零重疊；未來 Phase 2/3 下放單位長官或資訊室自訂權限時，
    僅須替換 PermissionResolver 實作，所有業務 API Guard 維持不變。
    """

    # 平台層專屬能力（零臨床權限）
    PLATFORM_OWNER_MANAGE = "PLATFORM_OWNER_MANAGE"
    PLATFORM_OWNER_RESCUE = "PLATFORM_OWNER_RESCUE"

    # 診所層管理與設定能力
    CLINIC_PROFILE_READ = "CLINIC_PROFILE_READ"
    CLINIC_PROFILE_MANAGE = "CLINIC_PROFILE_MANAGE"
    CLINIC_POLICY_MANAGE = "CLINIC_POLICY_MANAGE"
    STAFF_MANAGE_ALL = "STAFF_MANAGE_ALL"
    STAFF_MANAGE_GENERAL = "STAFF_MANAGE_GENERAL"

    # 安全稽核分級查閱能力
    AUDIT_READ_ALL = "AUDIT_READ_ALL"
    AUDIT_READ_STAFF = "AUDIT_READ_STAFF"


_PLATFORM_PERMISSIONS: frozenset[Permission] = frozenset(
    {
        Permission.PLATFORM_OWNER_MANAGE,
        Permission.PLATFORM_OWNER_RESCUE,
    }
)

_CLINIC_ROLE_PERMISSION_MAP: dict[ClinicRole, frozenset[Permission]] = {
    ClinicRole.CLINIC_OWNER: frozenset(
        {
            Permission.CLINIC_PROFILE_READ,
            Permission.CLINIC_PROFILE_MANAGE,
            Permission.CLINIC_POLICY_MANAGE,
            Permission.STAFF_MANAGE_ALL,
            Permission.STAFF_MANAGE_GENERAL,
            Permission.AUDIT_READ_ALL,
        }
    ),
    ClinicRole.ADMIN: frozenset(
        {
            Permission.CLINIC_PROFILE_READ,
            Permission.STAFF_MANAGE_GENERAL,
            Permission.AUDIT_READ_STAFF,
        }
    ),
    ClinicRole.DOCTOR: frozenset(),
    ClinicRole.NURSE: frozenset(),
    ClinicRole.PHARMACIST: frozenset(),
    ClinicRole.RECEPTIONIST: frozenset(),
}


class PermissionResolver:
    """Phase 1 靜態權限解析器（未來大 Phase 2 可無痛替換為資料庫驅動動態策略）。"""

    @staticmethod
    def resolve(
        account_scope: AccountScope,
        roles: Iterable[ClinicRole],
    ) -> frozenset[Permission]:
        """依據帳號層級與角色集合計算權限聯集，嚴格確保平台層與診所層零重疊。"""
        if account_scope == AccountScope.PLATFORM:
            return _PLATFORM_PERMISSIONS

        resolved: set[Permission] = set()
        for role in roles:
            resolved.update(_CLINIC_ROLE_PERMISSION_MAP.get(role, frozenset()))
        return frozenset(resolved)
