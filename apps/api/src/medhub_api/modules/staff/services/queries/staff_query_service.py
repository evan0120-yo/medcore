from collections.abc import Iterable, Sequence
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from medhub_api.common.db.unit_of_work import UnitOfWork
from medhub_api.common.enums.account_scope import AccountScope
from medhub_api.common.enums.clinic_role import ClinicRole
from medhub_api.common.enums.error_code import ErrorCode
from medhub_api.common.enums.locale import Locale
from medhub_api.common.exceptions.business_exception import BusinessException
from medhub_api.common.security.permissions import (
    PERMISSION_CATALOG,
    Permission,
    PermissionCatalog,
    PermissionOverrideEffect,
    PermissionResolver,
)
from medhub_api.modules.staff.dto.staff_dto import (
    BadgeSummaryDto,
    BadgeVerificationResultDto,
    ClinicOwnerSummaryDto,
    SchedulablePractitionerDto,
    StaffAuthSnapshotDto,
    StaffPractitionerStatusDto,
)
from medhub_api.modules.staff.dto.staff_management_dto import (
    PermissionCatalogItemDto,
    PermissionCatalogResponseDto,
    PermissionOverrideDto,
    StaffDetailResponseDto,
    StaffListItemDto,
    StaffListResponseDto,
)
from medhub_api.modules.staff.enums.credential_type import CredentialType
from medhub_api.modules.staff.models.user_model import UserModel
from medhub_api.modules.staff.repositories.user_credential_repository import (
    UserCredentialRepository,
)
from medhub_api.modules.staff.repositories.user_permission_override_repository import (
    UserPermissionOverrideRepository,
)
from medhub_api.modules.staff.repositories.user_repository import UserRepository
from medhub_api.modules.staff.repositories.user_role_repository import UserRoleRepository

_CATALOG_ORDER: dict[Permission, int] = {
    entry.code: index for index, entry in enumerate(PERMISSION_CATALOG)
}


def normalize_email(raw_email: str) -> str:
    """統一去前後空白並轉小寫（對齊 01_02/D-19）。"""
    return raw_email.strip().lower()


def sort_permissions(permissions: Iterable[Permission]) -> list[Permission]:
    """依權限目錄順序穩定排序診所權限（未收錄者按字面值排序）。"""
    return sorted(permissions, key=lambda p: (_CATALOG_ORDER.get(p, 999), p.value))


def _to_auth_snapshot(
    user: UserModel,
    roles: Sequence[ClinicRole],
    overrides: Sequence[tuple[Permission, PermissionOverrideEffect]] = (),
) -> StaffAuthSnapshotDto:
    return StaffAuthSnapshotDto(
        id=user.id,
        account_scope=AccountScope(user.account_scope),
        clinic_id=user.clinic_id,
        email=user.email,
        display_name=user.display_name,
        password_hash=user.password_hash,
        must_change_password=user.must_change_password,
        password_rescue_expires_at=user.password_rescue_expires_at,
        preferred_locale=Locale(user.preferred_locale) if user.preferred_locale else None,
        is_active=user.is_active,
        roles=frozenset(roles),
        created_at=user.created_at,
        permission_overrides=tuple(overrides),
        medical_license_number=user.medical_license_number,
        controlled_drug_license_number=user.controlled_drug_license_number,
        job_title=user.job_title,
        employee_code=user.employee_code,
        phone=user.phone,
        notes=user.notes,
    )


def build_staff_detail_dto(
    *,
    user: UserModel,
    roles: Sequence[ClinicRole],
    overrides: Sequence[tuple[Permission, PermissionOverrideEffect]],
    badge_display_hint: str | None,
    actor_permissions: frozenset[Permission],
) -> StaffDetailResponseDto:
    """組裝單一員工完整詳情 DTO（含 Hybrid RBAC 角色預設、覆寫差集與生效權限）。"""
    sorted_roles = sorted(set(roles), key=lambda r: r.value)
    role_defaults = PermissionResolver.resolve_role_defaults(sorted_roles)
    effective = PermissionResolver.resolve(
        AccountScope(user.account_scope),
        sorted_roles,
        overrides,
    )
    is_clinic_owner = ClinicRole.CLINIC_OWNER in sorted_roles
    has_manage_all = Permission.STAFF_MANAGE_ALL in actor_permissions
    can_manage = (not is_clinic_owner) or has_manage_all

    sorted_overrides = sorted(
        overrides,
        key=lambda pair: (_CATALOG_ORDER.get(pair[0], 999), pair[0].value),
    )

    return StaffDetailResponseDto(
        id=user.id,
        email=user.email,
        display_name=user.display_name,
        roles=sorted_roles,
        role_default_permissions=sort_permissions(role_defaults),
        permission_overrides=[
            PermissionOverrideDto(permission=perm, effect=effect)
            for perm, effect in sorted_overrides
        ],
        effective_permissions=sort_permissions(effective),
        medical_license_number=user.medical_license_number,
        controlled_drug_license_number=user.controlled_drug_license_number,
        job_title=user.job_title,
        employee_code=user.employee_code,
        phone=user.phone,
        notes=user.notes,
        has_password_set=user.password_hash is not None,
        must_change_password=user.must_change_password,
        has_bound_badge=badge_display_hint is not None,
        badge_display_hint=badge_display_hint,
        is_active=user.is_active,
        is_clinic_owner=is_clinic_owner,
        can_manage=can_manage,
        can_edit_permissions=has_manage_all,
        created_at=user.created_at,
        updated_at=user.updated_at,
    )


class StaffQueryService:
    """員工與帳號唯讀查詢服務（對齊 01_02/D-12、D-19、D-21、D-29 與 01_03/D-07、D-10）。"""

    def __init__(
        self,
        uow: UnitOfWork,
        user_repository: UserRepository,
        user_role_repository: UserRoleRepository,
        user_credential_repository: UserCredentialRepository,
        user_permission_override_repository: UserPermissionOverrideRepository | None = None,
    ) -> None:
        self._uow = uow
        self._user_repository = user_repository
        self._user_role_repository = user_role_repository
        self._user_credential_repository = user_credential_repository
        self._override_repository = (
            user_permission_override_repository or UserPermissionOverrideRepository()
        )

    async def find_auth_snapshot_by_id(
        self,
        user_id: UUID,
        *,
        session: AsyncSession | None = None,
    ) -> StaffAuthSnapshotDto | None:
        """即時查 DB 帳號最新快照（含角色與個人權限覆寫，確保停用與改權 0 秒生效）。"""
        if session is not None:
            return await self._load_snapshot_by_id(session, user_id)
        async with self._uow.read_session() as read_session:
            return await self._load_snapshot_by_id(read_session, user_id)

    async def _load_snapshot_by_id(
        self,
        session: AsyncSession,
        user_id: UUID,
    ) -> StaffAuthSnapshotDto | None:
        user = await self._user_repository.get_by_id(session, user_id)
        if user is None:
            return None
        roles = await self._user_role_repository.list_roles_by_user_id(session, user.id)
        overrides = await self._override_repository.list_by_user_id(session, user.id)
        return _to_auth_snapshot(user, roles, overrides)

    async def find_clinic_user_by_email(
        self,
        *,
        clinic_id: UUID,
        raw_email: str,
        session: AsyncSession | None = None,
    ) -> StaffAuthSnapshotDto | None:
        """以小寫正規化 Email 查詢指定診所之 CLINIC 帳號（對齊 D-19）。"""
        normalized = normalize_email(raw_email)
        if session is not None:
            return await self._load_clinic_user_by_email(session, clinic_id, normalized)

        async with self._uow.read_session(clinic_id=clinic_id) as read_session:
            return await self._load_clinic_user_by_email(read_session, clinic_id, normalized)

    async def _load_clinic_user_by_email(
        self,
        session: AsyncSession,
        clinic_id: UUID,
        normalized_email: str,
    ) -> StaffAuthSnapshotDto | None:
        user = await self._user_repository.get_by_clinic_and_email(
            session, clinic_id=clinic_id, normalized_email=normalized_email
        )
        if user is None:
            return None
        roles = await self._user_role_repository.list_roles_by_user_id(session, user.id)
        overrides = await self._override_repository.list_by_user_id(session, user.id)
        return _to_auth_snapshot(user, roles, overrides)

    async def find_platform_user_by_email(
        self,
        *,
        raw_email: str,
        session: AsyncSession | None = None,
    ) -> StaffAuthSnapshotDto | None:
        """以小寫正規化 Email 嚴格僅查詢 PLATFORM 帳號（對齊 D-09、D-19）。"""
        normalized = normalize_email(raw_email)
        if session is not None:
            user = await self._user_repository.get_platform_by_email(
                session, normalized_email=normalized
            )
            if user is None:
                return None
            return _to_auth_snapshot(user, [])

        async with self._uow.read_session() as read_session:
            user = await self._user_repository.get_platform_by_email(
                read_session, normalized_email=normalized
            )
            if user is None:
                return None
            return _to_auth_snapshot(user, [])

    async def verify_badge_credential(
        self,
        *,
        clinic_id: UUID,
        credential_hash: str,
        credential_type: CredentialType = CredentialType.STAFF_BADGE,
        session: AsyncSession | None = None,
    ) -> BadgeVerificationResultDto | None:
        """獨立解耦之實體憑證反查驗證（不綁 Session，供登入與未來 04/05 二次刷卡 Filter 共用，對齊 D-21）。"""
        if session is not None:
            return await self._verify_badge_in_session(
                session,
                clinic_id=clinic_id,
                credential_hash=credential_hash,
                credential_type=credential_type,
            )

        async with self._uow.read_session(clinic_id=clinic_id) as read_session:
            return await self._verify_badge_in_session(
                read_session,
                clinic_id=clinic_id,
                credential_hash=credential_hash,
                credential_type=credential_type,
            )

    async def _verify_badge_in_session(
        self,
        session: AsyncSession,
        *,
        clinic_id: UUID,
        credential_hash: str,
        credential_type: CredentialType,
    ) -> BadgeVerificationResultDto | None:
        credential = await self._user_credential_repository.find_by_clinic_type_and_hash(
            session,
            clinic_id=clinic_id,
            credential_type=credential_type,
            credential_hash=credential_hash,
        )
        if credential is None:
            return None

        user = await self._user_repository.get_by_id(session, credential.user_id)
        if (
            user is None
            or user.account_scope != AccountScope.CLINIC.value
            or user.clinic_id != clinic_id
            or not user.is_active
        ):
            return None

        roles = await self._user_role_repository.list_roles_by_user_id(session, user.id)
        overrides = await self._override_repository.list_by_user_id(session, user.id)
        return BadgeVerificationResultDto(
            user=_to_auth_snapshot(user, roles, overrides),
            display_hint=credential.display_hint,
        )

    async def get_badge_summary_for_user(
        self,
        user_id: UUID,
        *,
        session: AsyncSession | None = None,
    ) -> BadgeSummaryDto:
        """查詢單一帳號之員工卡綁定狀態與末 4 碼提示（絕不露原卡號，對齊 D-05、D-22）。"""
        if session is not None:
            credential = await self._user_credential_repository.find_latest_badge_for_user(
                session, user_id=user_id
            )
        else:
            async with self._uow.read_session() as read_session:
                credential = await self._user_credential_repository.find_latest_badge_for_user(
                    read_session, user_id=user_id
                )
        if credential is None:
            return BadgeSummaryDto(has_bound_badge=False, badge_display_hint=None)
        return BadgeSummaryDto(
            has_bound_badge=True,
            badge_display_hint=credential.display_hint,
        )

    async def list_clinic_owners(
        self,
        *,
        clinic_id: UUID,
        session: AsyncSession | None = None,
    ) -> list[ClinicOwnerSummaryDto]:
        """查詢指定診所之所有 CLINIC_OWNER 清單（嚴禁露出一般員工，對齊 D-29）。"""
        if session is not None:
            return await self._load_clinic_owners(session, clinic_id)

        async with self._uow.read_session(clinic_id=clinic_id) as read_session:
            return await self._load_clinic_owners(read_session, clinic_id)

    async def _load_clinic_owners(
        self,
        session: AsyncSession,
        clinic_id: UUID,
    ) -> list[ClinicOwnerSummaryDto]:
        owners = await self._user_repository.list_clinic_owners(session, clinic_id=clinic_id)
        badges = await self._user_credential_repository.list_badges_for_users(
            session,
            user_ids=[owner.id for owner in owners],
        )
        items: list[ClinicOwnerSummaryDto] = []
        for owner in owners:
            badge = badges.get(owner.id)
            items.append(
                ClinicOwnerSummaryDto(
                    id=owner.id,
                    email=owner.email,
                    display_name=owner.display_name,
                    is_active=owner.is_active,
                    must_change_password=owner.must_change_password,
                    has_bound_badge=badge is not None,
                    badge_display_hint=badge.display_hint if badge is not None else None,
                    password_rescue_expires_at=owner.password_rescue_expires_at,
                    created_at=owner.created_at,
                )
            )
        return items

    async def count_active_owners(
        self,
        clinic_id: UUID,
        *,
        session: AsyncSession | None = None,
    ) -> int:
        """統計指定診所有效 CLINIC_OWNER 人數（供高權限政策頁與 E1 檢核）。"""
        if session is not None:
            return await self._user_repository.count_active_owners(session, clinic_id=clinic_id)
        async with self._uow.read_session(clinic_id=clinic_id) as read_session:
            return await self._user_repository.count_active_owners(
                read_session, clinic_id=clinic_id
            )

    async def count_active_badged_owners(
        self,
        clinic_id: UUID,
        *,
        session: AsyncSession | None = None,
    ) -> int:
        """統計指定診所「有效且已綁員工卡」之 CLINIC_OWNER 人數（供 E4 / E5 檢核）。"""
        if session is not None:
            return await self._user_repository.count_active_badged_owners(
                session, clinic_id=clinic_id
            )
        async with self._uow.read_session(clinic_id=clinic_id) as read_session:
            return await self._user_repository.count_active_badged_owners(
                read_session, clinic_id=clinic_id
            )

    @staticmethod
    def get_permission_catalog() -> PermissionCatalogResponseDto:
        """讀取後端單一權威 Hybrid RBAC 24 項權限目錄與 6 角色預設映射（API #7，對齊 D-08）。"""
        return PermissionCatalogResponseDto(
            permissions=[
                PermissionCatalogItemDto(
                    code=entry.code,
                    group=entry.group,
                    implemented_in=entry.implemented_in,
                    is_owner_restricted=entry.is_owner_restricted,
                    is_statutory_clinical=entry.is_statutory_clinical,
                    default_roles=list(entry.default_roles),
                )
                for entry in PermissionCatalog.list_entries()
            ],
            role_defaults=PermissionCatalog.get_role_defaults_map(),
        )

    async def list_staff(
        self,
        *,
        clinic_id: UUID,
        actor_permissions: frozenset[Permission],
        keyword: str | None = None,
        role: ClinicRole | None = None,
        is_active: bool | None = None,
        has_bound_badge: bool | None = None,
        page: int = 1,
        page_size: int = 20,
        session: AsyncSession | None = None,
    ) -> StaffListResponseDto:
        """分頁查詢本診所員工清單，批次載入角色／綁卡／覆寫筆數防 N+1（API #8，對齊 D-10）。"""
        if session is not None:
            return await self._load_staff_list(
                session,
                clinic_id=clinic_id,
                actor_permissions=actor_permissions,
                keyword=keyword,
                role=role,
                is_active=is_active,
                has_bound_badge=has_bound_badge,
                page=page,
                page_size=page_size,
            )
        async with self._uow.read_session(clinic_id=clinic_id) as read_session:
            return await self._load_staff_list(
                read_session,
                clinic_id=clinic_id,
                actor_permissions=actor_permissions,
                keyword=keyword,
                role=role,
                is_active=is_active,
                has_bound_badge=has_bound_badge,
                page=page,
                page_size=page_size,
            )

    async def _load_staff_list(
        self,
        session: AsyncSession,
        *,
        clinic_id: UUID,
        actor_permissions: frozenset[Permission],
        keyword: str | None,
        role: ClinicRole | None,
        is_active: bool | None,
        has_bound_badge: bool | None,
        page: int,
        page_size: int,
    ) -> StaffListResponseDto:
        users, total = await self._user_repository.list_clinic_staff_paginated(
            session,
            clinic_id=clinic_id,
            keyword=keyword,
            role=role,
            is_active=is_active,
            has_bound_badge=has_bound_badge,
            page=page,
            page_size=page_size,
        )
        user_ids = [user.id for user in users]
        roles_map = await self._user_role_repository.list_roles_by_user_ids(session, user_ids)
        badges_map = await self._user_credential_repository.list_badges_for_users(
            session, user_ids=user_ids
        )
        overrides_map = await self._override_repository.list_by_user_ids(session, user_ids)

        has_manage_all = Permission.STAFF_MANAGE_ALL in actor_permissions
        items: list[StaffListItemDto] = []
        for user in users:
            user_roles = sorted(set(roles_map.get(user.id, [])), key=lambda r: r.value)
            is_owner = ClinicRole.CLINIC_OWNER in user_roles
            badge = badges_map.get(user.id)
            overrides = overrides_map.get(user.id, [])
            items.append(
                StaffListItemDto(
                    id=user.id,
                    email=user.email,
                    display_name=user.display_name,
                    roles=user_roles,
                    is_active=user.is_active,
                    is_clinic_owner=is_owner,
                    can_manage=(not is_owner) or has_manage_all,
                    has_password_set=user.password_hash is not None,
                    must_change_password=user.must_change_password,
                    has_bound_badge=badge is not None,
                    badge_display_hint=badge.display_hint if badge is not None else None,
                    override_count=len(overrides),
                    job_title=user.job_title,
                    employee_code=user.employee_code,
                    phone=user.phone,
                    created_at=user.created_at,
                )
            )
        return StaffListResponseDto(items=items, total=total, page=page, page_size=page_size)

    async def get_staff_detail(
        self,
        *,
        clinic_id: UUID,
        user_id: UUID,
        actor_permissions: frozenset[Permission],
        session: AsyncSession | None = None,
    ) -> StaffDetailResponseDto:
        """查詢單一員工完整詳情（跨診所、PLATFORM 或不存在一律回 404，對齊 API #9）。"""
        if session is not None:
            return await self._load_staff_detail(
                session,
                clinic_id=clinic_id,
                user_id=user_id,
                actor_permissions=actor_permissions,
            )
        async with self._uow.read_session(clinic_id=clinic_id) as read_session:
            return await self._load_staff_detail(
                read_session,
                clinic_id=clinic_id,
                user_id=user_id,
                actor_permissions=actor_permissions,
            )

    async def _load_staff_detail(
        self,
        session: AsyncSession,
        *,
        clinic_id: UUID,
        user_id: UUID,
        actor_permissions: frozenset[Permission],
    ) -> StaffDetailResponseDto:
        user = await self._user_repository.get_clinic_user_by_id(
            session, clinic_id=clinic_id, user_id=user_id
        )
        if user is None:
            raise BusinessException(
                code=ErrorCode.RESOURCE_NOT_FOUND,
                message_key="errors.common.notFound",
                status_code=404,
            )
        roles = await self._user_role_repository.list_roles_by_user_id(session, user.id)
        overrides = await self._override_repository.list_by_user_id(session, user.id)
        badge = await self._user_credential_repository.find_latest_badge_for_user(
            session, user_id=user.id
        )
        return build_staff_detail_dto(
            user=user,
            roles=roles,
            overrides=overrides,
            badge_display_hint=badge.display_hint if badge is not None else None,
            actor_permissions=actor_permissions,
        )

    @staticmethod
    def _pick_primary_clinical_role(roles: Sequence[ClinicRole]) -> ClinicRole:
        """挑選代表性主要臨床角色（優先臨床主診角色，不寫死僅限醫師，對齊 02_02/D-04）。"""
        priority = (
            ClinicRole.DOCTOR,
            ClinicRole.NURSE,
            ClinicRole.PHARMACIST,
            ClinicRole.CLINIC_OWNER,
            ClinicRole.ADMIN,
            ClinicRole.RECEPTIONIST,
        )
        role_set = set(roles)
        for candidate in priority:
            if candidate in role_set:
                return candidate
        return roles[0] if roles else ClinicRole.DOCTOR

    async def list_schedulable_practitioners(
        self,
        *,
        clinic_id: UUID,
        session: AsyncSession | None = None,
    ) -> list[SchedulablePractitionerDto]:
        """查詢本診所可擔任開診主診人員之啟用員工清單（由有效 Hybrid RBAC 能力 ENCOUNTER_WRITE 驅動，對齊 02_02/D-04）。"""
        if session is not None:
            return await self._load_schedulable_practitioners(session, clinic_id)
        async with self._uow.read_session(clinic_id=clinic_id) as read_session:
            return await self._load_schedulable_practitioners(read_session, clinic_id)

    async def _load_schedulable_practitioners(
        self,
        session: AsyncSession,
        clinic_id: UUID,
    ) -> list[SchedulablePractitionerDto]:
        users = await self._user_repository.list_active_clinic_users(session, clinic_id=clinic_id)
        if not users:
            return []
        user_ids = [user.id for user in users]
        roles_map = await self._user_role_repository.list_roles_by_user_ids(session, user_ids)
        overrides_map = await self._override_repository.list_by_user_ids(session, user_ids)

        result: list[SchedulablePractitionerDto] = []
        for user in users:
            user_roles = sorted(set(roles_map.get(user.id, [])), key=lambda r: r.value)
            effective = PermissionResolver.resolve(
                AccountScope.CLINIC,
                user_roles,
                overrides_map.get(user.id, []),
            )
            if Permission.ENCOUNTER_WRITE not in effective:
                continue
            result.append(
                SchedulablePractitionerDto(
                    id=user.id,
                    display_name=user.display_name,
                    primary_role=self._pick_primary_clinical_role(user_roles),
                    roles=tuple(user_roles),
                    job_title=user.job_title,
                )
            )
        return result

    async def get_schedulable_practitioner(
        self,
        *,
        clinic_id: UUID,
        user_id: UUID,
        session: AsyncSession | None = None,
    ) -> SchedulablePractitionerDto | None:
        """檢核單一員工是否為本診所啟用中且具備 ENCOUNTER_WRITE 能力之合格主診人員（對齊 02_02/D-04）。"""
        if session is not None:
            return await self._load_schedulable_practitioner(session, clinic_id, user_id)
        async with self._uow.read_session(clinic_id=clinic_id) as read_session:
            return await self._load_schedulable_practitioner(read_session, clinic_id, user_id)

    async def _load_schedulable_practitioner(
        self,
        session: AsyncSession,
        clinic_id: UUID,
        user_id: UUID,
    ) -> SchedulablePractitionerDto | None:
        user = await self._user_repository.get_clinic_user_by_id(
            session, clinic_id=clinic_id, user_id=user_id
        )
        if user is None or not user.is_active:
            return None
        user_roles = sorted(
            set(await self._user_role_repository.list_roles_by_user_id(session, user.id)),
            key=lambda r: r.value,
        )
        overrides = await self._override_repository.list_by_user_id(session, user.id)
        effective = PermissionResolver.resolve(AccountScope.CLINIC, user_roles, overrides)
        if Permission.ENCOUNTER_WRITE not in effective:
            return None
        return SchedulablePractitionerDto(
            id=user.id,
            display_name=user.display_name,
            primary_role=self._pick_primary_clinical_role(user_roles),
            roles=tuple(user_roles),
            job_title=user.job_title,
        )

    async def list_practitioner_statuses_by_ids(
        self,
        *,
        clinic_id: UUID,
        user_ids: Sequence[UUID],
        session: AsyncSession | None = None,
    ) -> dict[UUID, StaffPractitionerStatusDto]:
        """批次查詢多位員工現行啟用與 ENCOUNTER_WRITE 資格狀態（供週表範本呈現失格／停用警示）。"""
        unique_ids = list(dict.fromkeys(user_ids))
        if not unique_ids:
            return {}
        if session is not None:
            return await self._load_practitioner_statuses(session, clinic_id, unique_ids)
        async with self._uow.read_session(clinic_id=clinic_id) as read_session:
            return await self._load_practitioner_statuses(read_session, clinic_id, unique_ids)

    async def _load_practitioner_statuses(
        self,
        session: AsyncSession,
        clinic_id: UUID,
        user_ids: list[UUID],
    ) -> dict[UUID, StaffPractitionerStatusDto]:
        users = await self._user_repository.list_clinic_users_by_ids(
            session, clinic_id=clinic_id, user_ids=user_ids
        )
        if not users:
            return {}
        found_ids = [user.id for user in users]
        roles_map = await self._user_role_repository.list_roles_by_user_ids(session, found_ids)
        overrides_map = await self._override_repository.list_by_user_ids(session, found_ids)

        result: dict[UUID, StaffPractitionerStatusDto] = {}
        for user in users:
            user_roles = sorted(set(roles_map.get(user.id, [])), key=lambda r: r.value)
            effective = PermissionResolver.resolve(
                AccountScope.CLINIC,
                user_roles,
                overrides_map.get(user.id, []),
            )
            result[user.id] = StaffPractitionerStatusDto(
                id=user.id,
                display_name=user.display_name,
                is_active=user.is_active,
                is_eligible=user.is_active and (Permission.ENCOUNTER_WRITE in effective),
                primary_role=self._pick_primary_clinical_role(user_roles),
                roles=tuple(user_roles),
                job_title=user.job_title,
            )
        return result
