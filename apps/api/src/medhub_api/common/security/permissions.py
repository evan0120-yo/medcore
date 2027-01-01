from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from enum import StrEnum
from typing import cast

from medhub_api.common.enums.account_scope import AccountScope
from medhub_api.common.enums.clinic_role import ClinicRole


class PermissionGroup(StrEnum):
    """Hybrid RBAC 權限目錄 5 大業務模組分組（對齊 01_03/D-08）。"""

    CLINIC_ADMIN = "CLINIC_ADMIN"
    REGISTRATION = "REGISTRATION"
    ENCOUNTER = "ENCOUNTER"
    ORDER = "ORDER"
    PHARMACY = "PHARMACY"


class PermissionOverrideEffect(StrEnum):
    """個人細粒度權限差異覆寫效果（DENY 永遠優先於 ALLOW，對齊 01_03/D-07）。"""

    GRANT = "GRANT"
    DENY = "DENY"


class Permission(StrEnum):
    """全專案登入者語意化能力模型（對齊 01_02/D-06、01_03/D-07、D-08、02_01/D-07）。

    平台層權限與診所層權限嚴格零重疊；診所層涵蓋大 Phase 1 五大模組共 25 項細粒度能力。
    """

    # 平台層專屬能力（零臨床權限）
    PLATFORM_OWNER_MANAGE = "PLATFORM_OWNER_MANAGE"
    PLATFORM_OWNER_RESCUE = "PLATFORM_OWNER_RESCUE"

    # 1. 診所行政與安全（1.1 已啟用，7 項）
    CLINIC_PROFILE_READ = "CLINIC_PROFILE_READ"
    CLINIC_PROFILE_MANAGE = "CLINIC_PROFILE_MANAGE"
    CLINIC_POLICY_MANAGE = "CLINIC_POLICY_MANAGE"
    STAFF_MANAGE_ALL = "STAFF_MANAGE_ALL"
    STAFF_MANAGE_GENERAL = "STAFF_MANAGE_GENERAL"
    AUDIT_READ_ALL = "AUDIT_READ_ALL"
    AUDIT_READ_STAFF = "AUDIT_READ_STAFF"

    # 2. 掛號與候診（1.2 已啟用，5 項）
    PATIENT_READ = "PATIENT_READ"
    PATIENT_MANAGE = "PATIENT_MANAGE"
    REGISTRATION_MANAGE = "REGISTRATION_MANAGE"
    QUEUE_MANAGE = "QUEUE_MANAGE"
    CLINIC_SCHEDULE_MANAGE = "CLINIC_SCHEDULE_MANAGE"

    # 3. 初評與門診看診（1.2 起啟用臨床背景與防窺過敏史讀寫，1.3 啟用看診病歷，共 5 項）
    CLINICAL_BACKGROUND_EDIT = "CLINICAL_BACKGROUND_EDIT"
    ALLERGY_READ = "ALLERGY_READ"
    ALLERGY_EDIT = "ALLERGY_EDIT"
    ENCOUNTER_READ = "ENCOUNTER_READ"
    ENCOUNTER_WRITE = "ENCOUNTER_WRITE"

    # 4. 醫囑與護理執行（1.4 預配置，4 項）
    ORDER_CREATE = "ORDER_CREATE"
    ORDER_EXECUTION_OPERATE = "ORDER_EXECUTION_OPERATE"
    ORDER_STATUS_READ = "ORDER_STATUS_READ"
    ORDER_CATALOG_MANAGE = "ORDER_CATALOG_MANAGE"

    # 5. 處方與藥局發藥（1.5 預配置，4 項）
    PRESCRIPTION_CREATE = "PRESCRIPTION_CREATE"
    PRESCRIPTION_DISPENSE = "PRESCRIPTION_DISPENSE"
    PRESCRIPTION_STATUS_READ = "PRESCRIPTION_STATUS_READ"
    DRUG_CATALOG_MANAGE = "DRUG_CATALOG_MANAGE"


_ALL_SIX_CLINIC_ROLES: tuple[ClinicRole, ...] = (
    ClinicRole.CLINIC_OWNER,
    ClinicRole.ADMIN,
    ClinicRole.DOCTOR,
    ClinicRole.NURSE,
    ClinicRole.PHARMACIST,
    ClinicRole.RECEPTIONIST,
)


@dataclass(frozen=True, slots=True)
class PermissionCatalogEntry:
    """單一權限目錄元資料（單一權威定義，驅動後端解析與前端權限矩陣渲染，對齊 01_03/D-08）。"""

    code: Permission
    group: PermissionGroup
    implemented_in: str
    default_roles: tuple[ClinicRole, ...]
    is_owner_restricted: bool = False
    is_statutory_clinical: bool = False


_PLATFORM_PERMISSIONS: frozenset[Permission] = frozenset(
    {
        Permission.PLATFORM_OWNER_MANAGE,
        Permission.PLATFORM_OWNER_RESCUE,
    }
)

# 診所 4 項最高敏感管理權限（🔒 標記，禁止自鎖 DENY 且全診所至少 1 位有效負責人須完整持有，對齊 01_03/D-09）
OWNER_CRITICAL_PERMISSIONS: frozenset[Permission] = frozenset(
    {
        Permission.CLINIC_PROFILE_MANAGE,
        Permission.CLINIC_POLICY_MANAGE,
        Permission.STAFF_MANAGE_ALL,
        Permission.AUDIT_READ_ALL,
    }
)

# 大 Phase 1 五大模組 24 項診所權限單一權威目錄（對齊 01_03 開發文件 §資料模型 #5）
PERMISSION_CATALOG: tuple[PermissionCatalogEntry, ...] = (
    # CLINIC_ADMIN (7)
    PermissionCatalogEntry(
        code=Permission.CLINIC_PROFILE_READ,
        group=PermissionGroup.CLINIC_ADMIN,
        implemented_in="1.1",
        default_roles=(ClinicRole.CLINIC_OWNER, ClinicRole.ADMIN),
    ),
    PermissionCatalogEntry(
        code=Permission.CLINIC_PROFILE_MANAGE,
        group=PermissionGroup.CLINIC_ADMIN,
        implemented_in="1.1",
        default_roles=(ClinicRole.CLINIC_OWNER,),
        is_owner_restricted=True,
    ),
    PermissionCatalogEntry(
        code=Permission.CLINIC_POLICY_MANAGE,
        group=PermissionGroup.CLINIC_ADMIN,
        implemented_in="1.1",
        default_roles=(ClinicRole.CLINIC_OWNER,),
        is_owner_restricted=True,
    ),
    PermissionCatalogEntry(
        code=Permission.STAFF_MANAGE_ALL,
        group=PermissionGroup.CLINIC_ADMIN,
        implemented_in="1.1",
        default_roles=(ClinicRole.CLINIC_OWNER,),
        is_owner_restricted=True,
    ),
    PermissionCatalogEntry(
        code=Permission.STAFF_MANAGE_GENERAL,
        group=PermissionGroup.CLINIC_ADMIN,
        implemented_in="1.1",
        default_roles=(ClinicRole.CLINIC_OWNER, ClinicRole.ADMIN),
    ),
    PermissionCatalogEntry(
        code=Permission.AUDIT_READ_ALL,
        group=PermissionGroup.CLINIC_ADMIN,
        implemented_in="1.1",
        default_roles=(ClinicRole.CLINIC_OWNER,),
        is_owner_restricted=True,
    ),
    PermissionCatalogEntry(
        code=Permission.AUDIT_READ_STAFF,
        group=PermissionGroup.CLINIC_ADMIN,
        implemented_in="1.1",
        default_roles=(ClinicRole.CLINIC_OWNER, ClinicRole.ADMIN),
    ),
    # REGISTRATION (5)
    PermissionCatalogEntry(
        code=Permission.PATIENT_READ,
        group=PermissionGroup.REGISTRATION,
        implemented_in="1.2",
        default_roles=_ALL_SIX_CLINIC_ROLES,
    ),
    PermissionCatalogEntry(
        code=Permission.PATIENT_MANAGE,
        group=PermissionGroup.REGISTRATION,
        implemented_in="1.2",
        default_roles=(
            ClinicRole.CLINIC_OWNER,
            ClinicRole.ADMIN,
            ClinicRole.RECEPTIONIST,
            ClinicRole.DOCTOR,
        ),
    ),
    PermissionCatalogEntry(
        code=Permission.REGISTRATION_MANAGE,
        group=PermissionGroup.REGISTRATION,
        implemented_in="1.2",
        default_roles=(
            ClinicRole.CLINIC_OWNER,
            ClinicRole.ADMIN,
            ClinicRole.RECEPTIONIST,
            ClinicRole.DOCTOR,
        ),
    ),
    PermissionCatalogEntry(
        code=Permission.QUEUE_MANAGE,
        group=PermissionGroup.REGISTRATION,
        implemented_in="1.2",
        default_roles=(
            ClinicRole.CLINIC_OWNER,
            ClinicRole.ADMIN,
            ClinicRole.RECEPTIONIST,
            ClinicRole.NURSE,
            ClinicRole.DOCTOR,
        ),
    ),
    PermissionCatalogEntry(
        code=Permission.CLINIC_SCHEDULE_MANAGE,
        group=PermissionGroup.REGISTRATION,
        implemented_in="1.2",
        default_roles=(ClinicRole.CLINIC_OWNER, ClinicRole.ADMIN),
    ),
    # ENCOUNTER (5：1.2 啟用初診健康背景與防窺過敏史讀寫，1.3 啟用看診病歷)
    PermissionCatalogEntry(
        code=Permission.CLINICAL_BACKGROUND_EDIT,
        group=PermissionGroup.ENCOUNTER,
        implemented_in="1.2",
        default_roles=(ClinicRole.DOCTOR, ClinicRole.NURSE),
    ),
    PermissionCatalogEntry(
        code=Permission.ALLERGY_READ,
        group=PermissionGroup.ENCOUNTER,
        implemented_in="1.2",
        default_roles=(ClinicRole.DOCTOR, ClinicRole.NURSE, ClinicRole.PHARMACIST),
    ),
    PermissionCatalogEntry(
        code=Permission.ALLERGY_EDIT,
        group=PermissionGroup.ENCOUNTER,
        implemented_in="1.2",
        default_roles=(ClinicRole.DOCTOR, ClinicRole.NURSE, ClinicRole.PHARMACIST),
    ),
    PermissionCatalogEntry(
        code=Permission.ENCOUNTER_READ,
        group=PermissionGroup.ENCOUNTER,
        implemented_in="1.3",
        default_roles=(ClinicRole.DOCTOR, ClinicRole.NURSE, ClinicRole.PHARMACIST),
    ),
    PermissionCatalogEntry(
        code=Permission.ENCOUNTER_WRITE,
        group=PermissionGroup.ENCOUNTER,
        implemented_in="1.3",
        default_roles=(ClinicRole.DOCTOR,),
        is_statutory_clinical=True,
    ),
    # ORDER (4)
    PermissionCatalogEntry(
        code=Permission.ORDER_CREATE,
        group=PermissionGroup.ORDER,
        implemented_in="1.4",
        default_roles=(ClinicRole.DOCTOR,),
        is_statutory_clinical=True,
    ),
    PermissionCatalogEntry(
        code=Permission.ORDER_EXECUTION_OPERATE,
        group=PermissionGroup.ORDER,
        implemented_in="1.4",
        default_roles=(ClinicRole.NURSE, ClinicRole.DOCTOR),
        is_statutory_clinical=True,
    ),
    PermissionCatalogEntry(
        code=Permission.ORDER_STATUS_READ,
        group=PermissionGroup.ORDER,
        implemented_in="1.4",
        default_roles=_ALL_SIX_CLINIC_ROLES,
    ),
    PermissionCatalogEntry(
        code=Permission.ORDER_CATALOG_MANAGE,
        group=PermissionGroup.ORDER,
        implemented_in="1.4",
        default_roles=(ClinicRole.CLINIC_OWNER, ClinicRole.ADMIN),
    ),
    # PHARMACY (4)
    PermissionCatalogEntry(
        code=Permission.PRESCRIPTION_CREATE,
        group=PermissionGroup.PHARMACY,
        implemented_in="1.5",
        default_roles=(ClinicRole.DOCTOR,),
        is_statutory_clinical=True,
    ),
    PermissionCatalogEntry(
        code=Permission.PRESCRIPTION_DISPENSE,
        group=PermissionGroup.PHARMACY,
        implemented_in="1.5",
        default_roles=(ClinicRole.PHARMACIST,),
        is_statutory_clinical=True,
    ),
    PermissionCatalogEntry(
        code=Permission.PRESCRIPTION_STATUS_READ,
        group=PermissionGroup.PHARMACY,
        implemented_in="1.5",
        default_roles=_ALL_SIX_CLINIC_ROLES,
    ),
    PermissionCatalogEntry(
        code=Permission.DRUG_CATALOG_MANAGE,
        group=PermissionGroup.PHARMACY,
        implemented_in="1.5",
        default_roles=(ClinicRole.CLINIC_OWNER, ClinicRole.ADMIN, ClinicRole.PHARMACIST),
    ),
)

CLINIC_PERMISSIONS: frozenset[Permission] = frozenset(entry.code for entry in PERMISSION_CATALOG)


def _build_role_permission_map() -> dict[ClinicRole, frozenset[Permission]]:
    role_map: dict[ClinicRole, set[Permission]] = {role: set() for role in _ALL_SIX_CLINIC_ROLES}
    for entry in PERMISSION_CATALOG:
        for role in entry.default_roles:
            role_map[role].add(entry.code)
    return {role: frozenset(perms) for role, perms in role_map.items()}


_CLINIC_ROLE_PERMISSION_MAP: dict[ClinicRole, frozenset[Permission]] = _build_role_permission_map()


class PermissionCatalog:
    """後端單一權威權限目錄查詢工具（對齊 01_03/D-08）。"""

    @staticmethod
    def list_entries() -> tuple[PermissionCatalogEntry, ...]:
        """回傳全部 24 項診所權限元資料清單。"""
        return PERMISSION_CATALOG

    @staticmethod
    def get_role_defaults_map() -> dict[ClinicRole, list[Permission]]:
        """回傳 6 個固定角色各自預設開啟之權限清單（依目錄順序）。"""
        catalog_order = {entry.code: index for index, entry in enumerate(PERMISSION_CATALOG)}
        return {
            role: sorted(perms, key=lambda perm: catalog_order[perm])
            for role, perms in _CLINIC_ROLE_PERMISSION_MAP.items()
        }

    @staticmethod
    def is_clinic_permission(permission: Permission) -> bool:
        """判斷是否屬診所層受管權限（排除平台層專屬能力）。"""
        return permission in CLINIC_PERMISSIONS


class PermissionResolver:
    """Hybrid RBAC 權限解析器：角色預設聯集 ＋ 個人 GRANT/DENY 差異覆寫（對齊 01_03/D-07）。"""

    @staticmethod
    def resolve_role_defaults(roles: Iterable[ClinicRole]) -> frozenset[Permission]:
        """計算純角色集合之預設權限聯集（不含個人覆寫）。"""
        resolved: set[Permission] = set()
        for role in roles:
            resolved.update(_CLINIC_ROLE_PERMISSION_MAP.get(role, frozenset()))
        return frozenset(resolved)

    @staticmethod
    def resolve(
        account_scope: AccountScope,
        roles: Iterable[ClinicRole],
        overrides: Mapping[Permission, PermissionOverrideEffect]
        | Iterable[tuple[Permission, PermissionOverrideEffect]]
        | None = None,
    ) -> frozenset[Permission]:
        """依據帳號層級、角色集合與個人差異覆寫計算生效權限。

        公式：((⋃ role_defaults) ∪ GRANT) - DENY；PLATFORM 永遠回傳平台專屬集合且不套用覆寫。
        """
        if account_scope == AccountScope.PLATFORM:
            return _PLATFORM_PERMISSIONS

        resolved = set(PermissionResolver.resolve_role_defaults(roles))
        if overrides is not None:
            override_pairs: Iterable[tuple[Permission, PermissionOverrideEffect]] = (
                cast(Mapping[Permission, PermissionOverrideEffect], overrides).items()
                if isinstance(overrides, Mapping)
                else overrides
            )
            grants: set[Permission] = set()
            denies: set[Permission] = set()
            for permission, effect in override_pairs:
                if permission not in CLINIC_PERMISSIONS:
                    continue
                if effect == PermissionOverrideEffect.GRANT:
                    grants.add(permission)
                elif effect == PermissionOverrideEffect.DENY:
                    denies.add(permission)
            resolved.update(grants)
            resolved.difference_update(denies)
        return frozenset(resolved)
