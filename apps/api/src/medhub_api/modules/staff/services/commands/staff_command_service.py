from collections.abc import Sequence
from dataclasses import dataclass
from uuid import UUID

from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from medhub_api.common.enums.account_scope import AccountScope
from medhub_api.common.enums.clinic_role import ClinicRole
from medhub_api.common.enums.error_code import ErrorCode
from medhub_api.common.enums.locale import Locale
from medhub_api.common.exceptions.business_exception import BusinessException
from medhub_api.common.security.permissions import (
    OWNER_CRITICAL_PERMISSIONS,
    Permission,
    PermissionCatalog,
    PermissionOverrideEffect,
    PermissionResolver,
)
from medhub_api.modules.staff.dto.staff_dto import (
    ClinicOwnerSummaryDto,
    CreateClinicOwnerCommand,
    ResetOwnerPasswordForRescueCommand,
    StaffAuthSnapshotDto,
    UpdateUserLocaleCommand,
    UpdateUserPasswordCommand,
)
from medhub_api.modules.staff.dto.staff_management_dto import (
    CreateStaffRequestDto,
    PermissionOverrideDto,
    StaffDetailResponseDto,
    UpdateStaffRequestDto,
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
from medhub_api.modules.staff.services.queries.staff_query_service import (
    build_staff_detail_dto,
    normalize_email,
)

MIN_BADGE_CODE_LENGTH = 4


@dataclass(frozen=True, slots=True)
class NormalizedStaffExtensionFields:
    """經 trim 與長度檢核之員工 6 項預置擴充欄位。"""

    medical_license_number: str | None
    controlled_drug_license_number: str | None
    job_title: str | None
    employee_code: str | None
    phone: str | None
    notes: str | None

    def as_field_values_map(self) -> dict[str, str | None]:
        return {
            "medical_license_number": self.medical_license_number,
            "controlled_drug_license_number": self.controlled_drug_license_number,
            "job_title": self.job_title,
            "employee_code": self.employee_code,
            "phone": self.phone,
            "notes": self.notes,
        }


@dataclass(frozen=True, slots=True)
class CreateStaffResult:
    staff: StaffDetailResponseDto
    is_clinic_owner: bool
    after_data: dict[str, object]
    badge_display_hint: str | None
    overrides_after_data: list[dict[str, str]]


@dataclass(frozen=True, slots=True)
class UpdateStaffResult:
    staff: StaffDetailResponseDto
    target_is_clinic_owner: bool
    profile_changed: bool
    profile_before: dict[str, object]
    profile_after: dict[str, object]
    roles_changed: bool
    roles_before: list[str]
    roles_after: list[str]
    permissions_changed: bool
    permissions_before: list[dict[str, str]]
    permissions_after: list[dict[str, str]]


@dataclass(frozen=True, slots=True)
class DeactivateStaffResult:
    staff: StaffDetailResponseDto
    target_is_clinic_owner: bool
    unbound_badge_hints: list[str]


@dataclass(frozen=True, slots=True)
class BindBadgeResult:
    staff: StaffDetailResponseDto
    target_is_clinic_owner: bool
    was_replaced: bool
    old_display_hint: str | None
    new_display_hint: str


@dataclass(frozen=True, slots=True)
class UnbindBadgeResult:
    staff: StaffDetailResponseDto
    target_is_clinic_owner: bool
    old_display_hint: str


def _clean_optional(raw: str | None, *, max_length: int) -> str | None:
    if raw is None:
        return None
    trimmed = raw.strip()
    if not trimmed:
        return None
    if len(trimmed) > max_length:
        raise BusinessException(
            code=ErrorCode.VALIDATION_ERROR,
            message_key="errors.common.validationFailed",
            status_code=400,
        )
    return trimmed


def normalize_staff_extension_fields(
    *,
    medical_license_number: str | None,
    controlled_drug_license_number: str | None,
    job_title: str | None,
    employee_code: str | None,
    phone: str | None,
    notes: str | None,
) -> NormalizedStaffExtensionFields:
    """標準化員工 6 項預置擴充欄位（各縣市執照字號不卡過嚴正則，對齊 D-02）。"""
    return NormalizedStaffExtensionFields(
        medical_license_number=_clean_optional(medical_license_number, max_length=100),
        controlled_drug_license_number=_clean_optional(
            controlled_drug_license_number, max_length=100
        ),
        job_title=_clean_optional(job_title, max_length=100),
        employee_code=_clean_optional(employee_code, max_length=64),
        phone=_clean_optional(phone, max_length=50),
        notes=_clean_optional(notes, max_length=2000),
    )


def validate_badge_code(raw_badge_code: str) -> str:
    """標準化員工卡號並驗證 trim 後長度至少 4 碼。"""
    normalized = raw_badge_code.strip()
    if len(normalized) < MIN_BADGE_CODE_LENGTH:
        raise BusinessException(
            code=ErrorCode.INVALID_BADGE_CODE,
            message_key="errors.staff.invalidBadgeCode",
            status_code=400,
        )
    return normalized


def validate_and_normalize_overrides(
    overrides: Sequence[PermissionOverrideDto],
) -> list[tuple[Permission, PermissionOverrideEffect]]:
    """驗證個人權限覆寫項目皆屬合法診所層 Permission 且無重複。"""
    seen: set[Permission] = set()
    normalized: list[tuple[Permission, PermissionOverrideEffect]] = []
    for item in overrides:
        if not PermissionCatalog.is_clinic_permission(item.permission) or item.permission in seen:
            raise BusinessException(
                code=ErrorCode.INVALID_PERMISSION_OVERRIDE,
                message_key="errors.staff.invalidPermissionOverride",
                status_code=400,
                details={"permission": item.permission.value},
            )
        seen.add(item.permission)
        normalized.append((item.permission, item.effect))
    normalized.sort(key=lambda pair: pair[0].value)
    return normalized


def _staff_profile_audit_snapshot(user: UserModel) -> dict[str, object]:
    return {
        "displayName": user.display_name,
        "email": user.email,
        "medicalLicenseNumber": user.medical_license_number,
        "controlledDrugLicenseNumber": user.controlled_drug_license_number,
        "jobTitle": user.job_title,
        "employeeCode": user.employee_code,
        "phone": user.phone,
        "notes": user.notes,
    }


def _overrides_audit_list(
    overrides: Sequence[tuple[Permission, PermissionOverrideEffect]],
) -> list[dict[str, str]]:
    return [
        {"permission": perm.value, "effect": effect.value}
        for perm, effect in sorted(overrides, key=lambda pair: pair[0].value)
    ]


class StaffCommandService:
    """staff Boundary 內部寫入規則與狀態操作服務（僅供本模組 CommandUseCase 呼叫）。"""

    def __init__(
        self,
        user_repository: UserRepository,
        user_role_repository: UserRoleRepository,
        user_credential_repository: UserCredentialRepository,
        user_permission_override_repository: UserPermissionOverrideRepository | None = None,
    ) -> None:
        self._user_repository = user_repository
        self._user_role_repository = user_role_repository
        self._user_credential_repository = user_credential_repository
        self._override_repository = (
            user_permission_override_repository or UserPermissionOverrideRepository()
        )

    async def create_clinic_owner(
        self,
        session: AsyncSession,
        command: CreateClinicOwnerCommand,
    ) -> ClinicOwnerSummaryDto:
        """建立診所負責人帳號與 CLINIC_OWNER 角色，並驗證同診所 Email 不重複（含已停用 E10）。"""
        normalized_email = normalize_email(command.email)
        existing = await self._user_repository.get_by_clinic_and_email(
            session,
            clinic_id=command.clinic_id,
            normalized_email=normalized_email,
        )
        if existing is not None:
            raise BusinessException(
                code=ErrorCode.EMAIL_ALREADY_EXISTS,
                message_key="errors.staff.emailAlreadyExists",
                status_code=409,
            )

        try:
            user = await self._user_repository.create(
                session,
                account_scope=AccountScope.CLINIC,
                clinic_id=command.clinic_id,
                normalized_email=normalized_email,
                display_name=command.display_name.strip(),
                password_hash=command.password_hash,
                must_change_password=True,
                is_active=True,
            )
        except IntegrityError as exc:
            raise BusinessException(
                code=ErrorCode.EMAIL_ALREADY_EXISTS,
                message_key="errors.staff.emailAlreadyExists",
                status_code=409,
            ) from exc

        await self._user_role_repository.add_roles(
            session,
            user_id=user.id,
            roles=[ClinicRole.CLINIC_OWNER],
        )

        return ClinicOwnerSummaryDto(
            id=user.id,
            email=user.email,
            display_name=user.display_name,
            is_active=user.is_active,
            must_change_password=user.must_change_password,
            has_bound_badge=False,
            badge_display_hint=None,
            password_rescue_expires_at=user.password_rescue_expires_at,
            created_at=user.created_at,
        )

    async def reset_owner_password_for_rescue(
        self,
        session: AsyncSession,
        command: ResetOwnerPasswordForRescueCommand,
    ) -> ClinicOwnerSummaryDto:
        """重設目標有效診所負責人之一次性臨時密碼並開啟 E6 24 小時救援窗口（對齊 D-15、D-20）。"""
        user = await self._user_repository.get_by_id(session, command.user_id)
        if (
            user is None
            or user.account_scope != AccountScope.CLINIC.value
            or user.clinic_id != command.clinic_id
            or not user.is_active
        ):
            raise BusinessException(
                code=ErrorCode.TARGET_NOT_ACTIVE_OWNER,
                message_key="errors.platform.targetNotActiveOwner",
                status_code=400,
            )

        roles = await self._user_role_repository.list_roles_by_user_id(session, user.id)
        if ClinicRole.CLINIC_OWNER not in roles:
            raise BusinessException(
                code=ErrorCode.TARGET_NOT_ACTIVE_OWNER,
                message_key="errors.platform.targetNotActiveOwner",
                status_code=400,
            )

        updated = await self._user_repository.update_password(
            session,
            user=user,
            password_hash=command.password_hash,
            must_change_password=True,
            password_rescue_expires_at=command.rescue_expires_at,
            update_rescue_expiry=True,
        )
        badge = await self._user_credential_repository.find_latest_badge_for_user(
            session, user_id=updated.id
        )
        return ClinicOwnerSummaryDto(
            id=updated.id,
            email=updated.email,
            display_name=updated.display_name,
            is_active=updated.is_active,
            must_change_password=updated.must_change_password,
            has_bound_badge=badge is not None,
            badge_display_hint=badge.display_hint if badge is not None else None,
            password_rescue_expires_at=updated.password_rescue_expires_at,
            created_at=updated.created_at,
        )

    async def update_user_password(
        self,
        session: AsyncSession,
        command: UpdateUserPasswordCommand,
    ) -> StaffAuthSnapshotDto:
        """更新帳號密碼雜湊並清除 must_change_password 旗標（對齊 D-27）。"""
        user = await self._user_repository.get_by_id(session, command.user_id)
        if user is None:
            raise BusinessException(
                code=ErrorCode.RESOURCE_NOT_FOUND,
                message_key="errors.common.notFound",
                status_code=404,
            )

        updated = await self._user_repository.update_password(
            session,
            user=user,
            password_hash=command.password_hash,
            must_change_password=False,
        )
        roles = await self._user_role_repository.list_roles_by_user_id(session, updated.id)
        overrides = await self._override_repository.list_by_user_id(session, updated.id)
        return StaffAuthSnapshotDto(
            id=updated.id,
            account_scope=AccountScope(updated.account_scope),
            clinic_id=updated.clinic_id,
            email=updated.email,
            display_name=updated.display_name,
            password_hash=updated.password_hash,
            must_change_password=updated.must_change_password,
            password_rescue_expires_at=updated.password_rescue_expires_at,
            preferred_locale=Locale(updated.preferred_locale) if updated.preferred_locale else None,
            is_active=updated.is_active,
            roles=frozenset(roles),
            created_at=updated.created_at,
            permission_overrides=tuple(overrides),
            medical_license_number=updated.medical_license_number,
            controlled_drug_license_number=updated.controlled_drug_license_number,
            job_title=updated.job_title,
            employee_code=updated.employee_code,
            phone=updated.phone,
            notes=updated.notes,
        )

    async def update_user_locale(
        self,
        session: AsyncSession,
        command: UpdateUserLocaleCommand,
    ) -> Locale:
        """更新帳號個人語系偏好（對齊 D-28）。"""
        user = await self._user_repository.get_by_id(session, command.user_id)
        if user is None:
            raise BusinessException(
                code=ErrorCode.RESOURCE_NOT_FOUND,
                message_key="errors.common.notFound",
                status_code=404,
            )

        await self._user_repository.update_preferred_locale(
            session,
            user=user,
            preferred_locale=command.preferred_locale.value,
        )
        return command.preferred_locale

    def validate_create_authorization(
        self,
        *,
        actor_permissions: frozenset[Permission],
        roles: Sequence[ClinicRole],
        overrides: Sequence[PermissionOverrideDto],
    ) -> tuple[list[ClinicRole], list[tuple[Permission, PermissionOverrideEffect]]]:
        """驗證建檔 E2 權限、防提權與合法覆寫項目（對齊 D-09、D-10）。"""
        unique_roles = sorted(set(roles), key=lambda r: r.value)
        has_manage_all = Permission.STAFF_MANAGE_ALL in actor_permissions
        if not has_manage_all:
            if ClinicRole.CLINIC_OWNER in unique_roles:
                raise BusinessException(
                    code=ErrorCode.FORBIDDEN,
                    message_key="errors.auth.forbidden",
                    status_code=403,
                )
            if len(overrides) > 0:
                raise BusinessException(
                    code=ErrorCode.FORBIDDEN,
                    message_key="errors.auth.forbidden",
                    status_code=403,
                )
        normalized_overrides = validate_and_normalize_overrides(overrides)
        return unique_roles, normalized_overrides

    async def create_staff(
        self,
        session: AsyncSession,
        *,
        clinic_id: UUID,
        actor_permissions: frozenset[Permission],
        payload: CreateStaffRequestDto,
        unique_roles: Sequence[ClinicRole],
        normalized_fields: NormalizedStaffExtensionFields,
        normalized_overrides: Sequence[tuple[Permission, PermissionOverrideEffect]],
        password_hash: str | None,
        must_change_password: bool,
        badge_hash: str | None,
        badge_display_hint: str | None,
    ) -> CreateStaffResult:
        """建立員工帳號、角色、選配個人覆寫與選配現場綁卡（驗證 E8、E10）。"""
        normalized_email = normalize_email(payload.email)
        display_name = payload.display_name.strip()
        if not display_name:
            raise BusinessException(
                code=ErrorCode.VALIDATION_ERROR,
                message_key="errors.common.validationFailed",
                status_code=400,
            )

        # E10：同診所 Email 唯一（含已停用帳號）
        existing_email = await self._user_repository.get_by_clinic_and_email(
            session, clinic_id=clinic_id, normalized_email=normalized_email
        )
        if existing_email is not None:
            raise BusinessException(
                code=ErrorCode.EMAIL_ALREADY_EXISTS,
                message_key="errors.staff.emailAlreadyExists",
                status_code=409,
            )

        # E8：若帶選配員工卡，驗證卡號全診所唯一
        if badge_hash is not None:
            existing_badge = await self._user_credential_repository.find_by_clinic_type_and_hash(
                session,
                clinic_id=clinic_id,
                credential_type=CredentialType.STAFF_BADGE,
                credential_hash=badge_hash,
            )
            if existing_badge is not None:
                raise BusinessException(
                    code=ErrorCode.BADGE_ALREADY_BOUND,
                    message_key="errors.staff.badgeAlreadyBound",
                    status_code=409,
                )

        try:
            user = await self._user_repository.create(
                session,
                account_scope=AccountScope.CLINIC,
                clinic_id=clinic_id,
                normalized_email=normalized_email,
                display_name=display_name,
                password_hash=password_hash,
                must_change_password=must_change_password,
                medical_license_number=normalized_fields.medical_license_number,
                controlled_drug_license_number=normalized_fields.controlled_drug_license_number,
                job_title=normalized_fields.job_title,
                employee_code=normalized_fields.employee_code,
                phone=normalized_fields.phone,
                notes=normalized_fields.notes,
                is_active=True,
            )
        except IntegrityError as exc:
            raise BusinessException(
                code=ErrorCode.EMAIL_ALREADY_EXISTS,
                message_key="errors.staff.emailAlreadyExists",
                status_code=409,
            ) from exc

        await self._user_role_repository.add_roles(session, user_id=user.id, roles=unique_roles)
        if normalized_overrides:
            await self._override_repository.replace_for_user(
                session,
                clinic_id=clinic_id,
                user_id=user.id,
                overrides=normalized_overrides,
            )

        if badge_hash is not None and badge_display_hint is not None:
            try:
                await self._user_credential_repository.create(
                    session,
                    clinic_id=clinic_id,
                    user_id=user.id,
                    credential_type=CredentialType.STAFF_BADGE,
                    credential_hash=badge_hash,
                    display_hint=badge_display_hint,
                )
            except IntegrityError as exc:
                raise BusinessException(
                    code=ErrorCode.BADGE_ALREADY_BOUND,
                    message_key="errors.staff.badgeAlreadyBound",
                    status_code=409,
                ) from exc

        detail = build_staff_detail_dto(
            user=user,
            roles=unique_roles,
            overrides=normalized_overrides,
            badge_display_hint=badge_display_hint,
            actor_permissions=actor_permissions,
        )
        after_data = _staff_profile_audit_snapshot(user)
        after_data["roles"] = [role.value for role in unique_roles]
        after_data["hasPasswordSet"] = user.password_hash is not None
        after_data["hasBoundBadge"] = badge_display_hint is not None
        return CreateStaffResult(
            staff=detail,
            is_clinic_owner=ClinicRole.CLINIC_OWNER in unique_roles,
            after_data=after_data,
            badge_display_hint=badge_display_hint,
            overrides_after_data=_overrides_audit_list(normalized_overrides),
        )

    async def _count_owners_with_full_critical_permissions(
        self,
        session: AsyncSession,
        *,
        clinic_id: UUID,
        override_user_id: UUID | None = None,
        override_user_is_active: bool | None = None,
        override_user_roles: Sequence[ClinicRole] | None = None,
        override_user_overrides: Sequence[tuple[Permission, PermissionOverrideEffect]]
        | None = None,
    ) -> int:
        """計算變更模擬後全診所仍具完整 4 項核心管理權之有效 CLINIC_OWNER 人數（對齊 D-09、E1）。"""
        active_owners = await self._user_repository.list_active_clinic_owners(
            session, clinic_id=clinic_id
        )
        owner_ids = [owner.id for owner in active_owners]
        roles_map = await self._user_role_repository.list_roles_by_user_ids(session, owner_ids)
        overrides_map = await self._override_repository.list_by_user_ids(session, owner_ids)

        qualified_count = 0
        seen_override_user = False

        for owner in active_owners:
            if override_user_id is not None and owner.id == override_user_id:
                seen_override_user = True
                if not override_user_is_active:
                    continue
                eff_roles = list(override_user_roles or [])
                if ClinicRole.CLINIC_OWNER not in eff_roles:
                    continue
                eff_overrides = list(override_user_overrides or [])
            else:
                eff_roles = roles_map.get(owner.id, [])
                eff_overrides = overrides_map.get(owner.id, [])

            resolved = PermissionResolver.resolve(AccountScope.CLINIC, eff_roles, eff_overrides)
            if OWNER_CRITICAL_PERMISSIONS.issubset(resolved):
                qualified_count += 1

        if (
            override_user_id is not None
            and not seen_override_user
            and override_user_is_active
            and override_user_roles is not None
            and ClinicRole.CLINIC_OWNER in override_user_roles
        ):
            resolved = PermissionResolver.resolve(
                AccountScope.CLINIC,
                override_user_roles,
                override_user_overrides or (),
            )
            if OWNER_CRITICAL_PERMISSIONS.issubset(resolved):
                qualified_count += 1

        return qualified_count

    async def update_staff(
        self,
        session: AsyncSession,
        *,
        clinic_id: UUID,
        actor_user_id: UUID,
        actor_permissions: frozenset[Permission],
        target_user_id: UUID,
        payload: UpdateStaffRequestDto,
        normalized_fields: NormalizedStaffExtensionFields,
        allow_password_login: bool,
    ) -> UpdateStaffResult:
        """編輯員工資料、角色與 Hybrid RBAC 覆寫（驗證 E1/E2/E5/E10 與防自鎖，對齊流程 3）。"""
        user = await self._user_repository.get_clinic_user_by_id(
            session, clinic_id=clinic_id, user_id=target_user_id
        )
        if user is None:
            raise BusinessException(
                code=ErrorCode.RESOURCE_NOT_FOUND,
                message_key="errors.common.notFound",
                status_code=404,
            )

        old_roles = sorted(
            set(await self._user_role_repository.list_roles_by_user_id(session, user.id)),
            key=lambda r: r.value,
        )
        old_overrides = sorted(
            await self._override_repository.list_by_user_id(session, user.id),
            key=lambda pair: pair[0].value,
        )
        old_badge = await self._user_credential_repository.find_latest_badge_for_user(
            session, user_id=user.id
        )

        new_roles = sorted(set(payload.roles), key=lambda r: r.value)
        was_owner = ClinicRole.CLINIC_OWNER in old_roles
        will_be_owner = ClinicRole.CLINIC_OWNER in new_roles
        has_manage_all = Permission.STAFF_MANAGE_ALL in actor_permissions

        # E2 ＆ 防提權：無 STAFF_MANAGE_ALL 禁動負責人、禁賦予負責人、禁動 permission_overrides
        if not has_manage_all and (
            was_owner or will_be_owner or payload.permission_overrides is not None
        ):
            raise BusinessException(
                code=ErrorCode.FORBIDDEN,
                message_key="errors.auth.forbidden",
                status_code=403,
            )

        new_overrides = (
            validate_and_normalize_overrides(payload.permission_overrides)
            if payload.permission_overrides is not None
            else old_overrides
        )

        # 防手滑自鎖（D-09、D-12）
        if user.id == actor_user_id:
            if (was_owner and not will_be_owner) or (
                ClinicRole.ADMIN in old_roles and ClinicRole.ADMIN not in new_roles
            ):
                raise BusinessException(
                    code=ErrorCode.CANNOT_REMOVE_OWN_MANAGEMENT_ROLE,
                    message_key="errors.staff.cannotRemoveOwnManagementRole",
                    status_code=400,
                )
            for perm, effect in new_overrides:
                if perm in OWNER_CRITICAL_PERMISSIONS and effect == PermissionOverrideEffect.DENY:
                    raise BusinessException(
                        code=ErrorCode.CANNOT_DENY_OWN_CRITICAL_PERMISSION,
                        message_key="errors.staff.cannotDenyOwnCriticalPermission",
                        status_code=400,
                    )

        # E1 ＋ 最後負責人核心管理權底線 ＋ E5 擴大防護（D-06、D-09）
        if user.is_active and (was_owner or will_be_owner):
            qualified_owners = await self._count_owners_with_full_critical_permissions(
                session,
                clinic_id=clinic_id,
                override_user_id=user.id,
                override_user_is_active=user.is_active,
                override_user_roles=new_roles,
                override_user_overrides=new_overrides,
            )
            if qualified_owners < 1:
                raise BusinessException(
                    code=ErrorCode.LAST_ACTIVE_OWNER_PROTECTED,
                    message_key="errors.staff.lastActiveOwnerProtected",
                    status_code=400,
                )

            if (
                not allow_password_login
                and was_owner
                and not will_be_owner
                and old_badge is not None
            ):
                active_badged_owners = await self._user_repository.count_active_badged_owners(
                    session, clinic_id=clinic_id
                )
                if active_badged_owners <= 1:
                    raise BusinessException(
                        code=ErrorCode.LAST_BADGED_OWNER_PROTECTED,
                        message_key="errors.staff.lastBadgedOwnerProtected",
                        status_code=400,
                    )

        # E10：更新 Email 時驗證本診所唯一（含已停用帳號）
        normalized_email = normalize_email(payload.email)
        display_name = payload.display_name.strip()
        if not display_name:
            raise BusinessException(
                code=ErrorCode.VALIDATION_ERROR,
                message_key="errors.common.validationFailed",
                status_code=400,
            )
        if normalized_email != user.email:
            existing_email = await self._user_repository.get_by_clinic_and_email(
                session, clinic_id=clinic_id, normalized_email=normalized_email
            )
            if existing_email is not None and existing_email.id != user.id:
                raise BusinessException(
                    code=ErrorCode.EMAIL_ALREADY_EXISTS,
                    message_key="errors.staff.emailAlreadyExists",
                    status_code=409,
                )

        profile_before = _staff_profile_audit_snapshot(user)
        try:
            updated = await self._user_repository.update_staff_profile(
                session,
                user=user,
                normalized_email=normalized_email,
                display_name=display_name,
                medical_license_number=normalized_fields.medical_license_number,
                controlled_drug_license_number=normalized_fields.controlled_drug_license_number,
                job_title=normalized_fields.job_title,
                employee_code=normalized_fields.employee_code,
                phone=normalized_fields.phone,
                notes=normalized_fields.notes,
            )
        except IntegrityError as exc:
            raise BusinessException(
                code=ErrorCode.EMAIL_ALREADY_EXISTS,
                message_key="errors.staff.emailAlreadyExists",
                status_code=409,
            ) from exc
        profile_after = _staff_profile_audit_snapshot(updated)
        profile_changed = profile_before != profile_after

        roles_changed = old_roles != new_roles
        if roles_changed:
            await self._user_role_repository.replace_roles(
                session, user_id=updated.id, roles=new_roles
            )

        permissions_changed = (
            payload.permission_overrides is not None and old_overrides != new_overrides
        )
        if permissions_changed:
            await self._override_repository.replace_for_user(
                session,
                clinic_id=clinic_id,
                user_id=updated.id,
                overrides=new_overrides,
            )

        detail = build_staff_detail_dto(
            user=updated,
            roles=new_roles,
            overrides=new_overrides,
            badge_display_hint=old_badge.display_hint if old_badge is not None else None,
            actor_permissions=actor_permissions,
        )
        return UpdateStaffResult(
            staff=detail,
            target_is_clinic_owner=was_owner or will_be_owner,
            profile_changed=profile_changed,
            profile_before=profile_before,
            profile_after=profile_after,
            roles_changed=roles_changed,
            roles_before=[role.value for role in old_roles],
            roles_after=[role.value for role in new_roles],
            permissions_changed=permissions_changed,
            permissions_before=_overrides_audit_list(old_overrides),
            permissions_after=_overrides_audit_list(new_overrides),
        )

    async def deactivate_staff(
        self,
        session: AsyncSession,
        *,
        clinic_id: UUID,
        actor_user_id: UUID,
        actor_permissions: frozenset[Permission],
        target_user_id: UUID,
        allow_password_login: bool,
    ) -> DeactivateStaffResult:
        """停用員工帳號並清空綁定員工卡（驗證防自鎖、E1、E2、E5，對齊流程 2）。"""
        user = await self._user_repository.get_clinic_user_by_id(
            session, clinic_id=clinic_id, user_id=target_user_id
        )
        if user is None:
            raise BusinessException(
                code=ErrorCode.RESOURCE_NOT_FOUND,
                message_key="errors.common.notFound",
                status_code=404,
            )

        if user.id == actor_user_id:
            raise BusinessException(
                code=ErrorCode.CANNOT_DEACTIVATE_SELF,
                message_key="errors.staff.cannotDeactivateSelf",
                status_code=400,
            )

        roles = await self._user_role_repository.list_roles_by_user_id(session, user.id)
        is_owner = ClinicRole.CLINIC_OWNER in roles
        if is_owner and Permission.STAFF_MANAGE_ALL not in actor_permissions:
            raise BusinessException(
                code=ErrorCode.FORBIDDEN,
                message_key="errors.auth.forbidden",
                status_code=403,
            )

        if not user.is_active:
            raise BusinessException(
                code=ErrorCode.STAFF_ALREADY_INACTIVE,
                message_key="errors.staff.alreadyInactive",
                status_code=400,
            )

        old_badge = await self._user_credential_repository.find_latest_badge_for_user(
            session, user_id=user.id
        )
        if is_owner:
            # E1：停用後仍須保留至少 1 位具完整核心管理權之有效負責人
            remaining_qualified = await self._count_owners_with_full_critical_permissions(
                session,
                clinic_id=clinic_id,
                override_user_id=user.id,
                override_user_is_active=False,
                override_user_roles=roles,
            )
            if remaining_qualified < 1:
                raise BusinessException(
                    code=ErrorCode.LAST_ACTIVE_OWNER_PROTECTED,
                    message_key="errors.staff.lastActiveOwnerProtected",
                    status_code=400,
                )

            # E5 擴大防護：僅員工卡模式下不可停用最後一位已綁卡有效負責人
            if not allow_password_login and old_badge is not None:
                active_badged_owners = await self._user_repository.count_active_badged_owners(
                    session, clinic_id=clinic_id
                )
                if active_badged_owners <= 1:
                    raise BusinessException(
                        code=ErrorCode.LAST_BADGED_OWNER_PROTECTED,
                        message_key="errors.staff.lastBadgedOwnerProtected",
                        status_code=400,
                    )

        updated = await self._user_repository.set_active(session, user=user, is_active=False)
        unbound_hints = await self._user_credential_repository.delete_for_user(
            session, user_id=updated.id
        )
        overrides = await self._override_repository.list_by_user_id(session, updated.id)
        detail = build_staff_detail_dto(
            user=updated,
            roles=roles,
            overrides=overrides,
            badge_display_hint=None,
            actor_permissions=actor_permissions,
        )
        return DeactivateStaffResult(
            staff=detail,
            target_is_clinic_owner=is_owner,
            unbound_badge_hints=unbound_hints,
        )

    async def reactivate_staff(
        self,
        session: AsyncSession,
        *,
        clinic_id: UUID,
        actor_permissions: frozenset[Permission],
        target_user_id: UUID,
    ) -> tuple[StaffDetailResponseDto, bool]:
        """重新啟用已停用帳號（維持未綁卡須重綁，對齊 API #13）。"""
        user = await self._user_repository.get_clinic_user_by_id(
            session, clinic_id=clinic_id, user_id=target_user_id
        )
        if user is None:
            raise BusinessException(
                code=ErrorCode.RESOURCE_NOT_FOUND,
                message_key="errors.common.notFound",
                status_code=404,
            )

        roles = await self._user_role_repository.list_roles_by_user_id(session, user.id)
        is_owner = ClinicRole.CLINIC_OWNER in roles
        if is_owner and Permission.STAFF_MANAGE_ALL not in actor_permissions:
            raise BusinessException(
                code=ErrorCode.FORBIDDEN,
                message_key="errors.auth.forbidden",
                status_code=403,
            )

        if user.is_active:
            raise BusinessException(
                code=ErrorCode.STAFF_ALREADY_ACTIVE,
                message_key="errors.staff.alreadyActive",
                status_code=400,
            )

        updated = await self._user_repository.set_active(session, user=user, is_active=True)
        overrides = await self._override_repository.list_by_user_id(session, updated.id)
        badge = await self._user_credential_repository.find_latest_badge_for_user(
            session, user_id=updated.id
        )
        detail = build_staff_detail_dto(
            user=updated,
            roles=roles,
            overrides=overrides,
            badge_display_hint=badge.display_hint if badge is not None else None,
            actor_permissions=actor_permissions,
        )
        return detail, is_owner

    async def validate_and_reset_staff_password(
        self,
        session: AsyncSession,
        *,
        clinic_id: UUID,
        actor_user_id: UUID,
        actor_permissions: frozenset[Permission],
        target_user_id: UUID,
        new_password_hash: str,
    ) -> bool:
        """驗證防自踢／E2／有效狀態並重設員工一次性臨時密碼（回傳 target_is_clinic_owner）。"""
        user = await self._user_repository.get_clinic_user_by_id(
            session, clinic_id=clinic_id, user_id=target_user_id
        )
        if user is None:
            raise BusinessException(
                code=ErrorCode.RESOURCE_NOT_FOUND,
                message_key="errors.common.notFound",
                status_code=404,
            )

        if user.id == actor_user_id:
            raise BusinessException(
                code=ErrorCode.CANNOT_RESET_OWN_PASSWORD_HERE,
                message_key="errors.staff.cannotResetOwnPasswordHere",
                status_code=400,
            )

        roles = await self._user_role_repository.list_roles_by_user_id(session, user.id)
        is_owner = ClinicRole.CLINIC_OWNER in roles
        if is_owner and Permission.STAFF_MANAGE_ALL not in actor_permissions:
            raise BusinessException(
                code=ErrorCode.FORBIDDEN,
                message_key="errors.auth.forbidden",
                status_code=403,
            )

        if not user.is_active:
            raise BusinessException(
                code=ErrorCode.STAFF_INACTIVE,
                message_key="errors.staff.inactive",
                status_code=400,
            )

        await self._user_repository.update_password(
            session,
            user=user,
            password_hash=new_password_hash,
            must_change_password=True,
        )
        return is_owner

    async def bind_or_replace_badge(
        self,
        session: AsyncSession,
        *,
        clinic_id: UUID,
        actor_permissions: frozenset[Permission],
        target_user_id: UUID,
        badge_hash: str,
        badge_display_hint: str,
    ) -> BindBadgeResult:
        """單一交易原子綁定或換綁員工卡（驗 E2、E8，滿足 E5 換綁不斷鏈與 E7，對齊 D-13）。"""
        user = await self._user_repository.get_clinic_user_by_id(
            session, clinic_id=clinic_id, user_id=target_user_id
        )
        if user is None:
            raise BusinessException(
                code=ErrorCode.RESOURCE_NOT_FOUND,
                message_key="errors.common.notFound",
                status_code=404,
            )

        roles = await self._user_role_repository.list_roles_by_user_id(session, user.id)
        is_owner = ClinicRole.CLINIC_OWNER in roles
        if is_owner and Permission.STAFF_MANAGE_ALL not in actor_permissions:
            raise BusinessException(
                code=ErrorCode.FORBIDDEN,
                message_key="errors.auth.forbidden",
                status_code=403,
            )

        if not user.is_active:
            raise BusinessException(
                code=ErrorCode.STAFF_INACTIVE,
                message_key="errors.staff.inactive",
                status_code=400,
            )

        # E8：全診所防重複卡號
        existing_badge = await self._user_credential_repository.find_by_clinic_type_and_hash(
            session,
            clinic_id=clinic_id,
            credential_type=CredentialType.STAFF_BADGE,
            credential_hash=badge_hash,
        )
        if existing_badge is not None:
            if existing_badge.user_id == user.id:
                raise BusinessException(
                    code=ErrorCode.BADGE_ALREADY_BOUND_TO_SAME_USER,
                    message_key="errors.staff.badgeAlreadyBoundToSameUser",
                    status_code=409,
                )
            raise BusinessException(
                code=ErrorCode.BADGE_ALREADY_BOUND,
                message_key="errors.staff.badgeAlreadyBound",
                status_code=409,
            )

        old_hints = await self._user_credential_repository.delete_for_user(
            session,
            user_id=user.id,
            credential_type=CredentialType.STAFF_BADGE,
        )
        try:
            await self._user_credential_repository.create(
                session,
                clinic_id=clinic_id,
                user_id=user.id,
                credential_type=CredentialType.STAFF_BADGE,
                credential_hash=badge_hash,
                display_hint=badge_display_hint,
            )
        except IntegrityError as exc:
            raise BusinessException(
                code=ErrorCode.BADGE_ALREADY_BOUND,
                message_key="errors.staff.badgeAlreadyBound",
                status_code=409,
            ) from exc

        overrides = await self._override_repository.list_by_user_id(session, user.id)
        detail = build_staff_detail_dto(
            user=user,
            roles=roles,
            overrides=overrides,
            badge_display_hint=badge_display_hint,
            actor_permissions=actor_permissions,
        )
        return BindBadgeResult(
            staff=detail,
            target_is_clinic_owner=is_owner,
            was_replaced=len(old_hints) > 0,
            old_display_hint=old_hints[0] if old_hints else None,
            new_display_hint=badge_display_hint,
        )

    async def unbind_badge(
        self,
        session: AsyncSession,
        *,
        clinic_id: UUID,
        actor_permissions: frozenset[Permission],
        target_user_id: UUID,
        allow_password_login: bool,
    ) -> UnbindBadgeResult:
        """掛失／解除員工卡綁定並物理清空可回收（驗證 E2、E5，對齊 D-06、D-13）。"""
        user = await self._user_repository.get_clinic_user_by_id(
            session, clinic_id=clinic_id, user_id=target_user_id
        )
        if user is None:
            raise BusinessException(
                code=ErrorCode.RESOURCE_NOT_FOUND,
                message_key="errors.common.notFound",
                status_code=404,
            )

        roles = await self._user_role_repository.list_roles_by_user_id(session, user.id)
        is_owner = ClinicRole.CLINIC_OWNER in roles
        if is_owner and Permission.STAFF_MANAGE_ALL not in actor_permissions:
            raise BusinessException(
                code=ErrorCode.FORBIDDEN,
                message_key="errors.auth.forbidden",
                status_code=403,
            )

        current_badge = await self._user_credential_repository.find_latest_badge_for_user(
            session, user_id=user.id
        )
        if current_badge is None:
            raise BusinessException(
                code=ErrorCode.BADGE_NOT_BOUND,
                message_key="errors.staff.badgeNotBound",
                status_code=400,
            )

        # E5 防鎖死：僅員工卡模式下，若移除後剩餘有效已綁卡負責人 < 1 必擋
        if not allow_password_login and user.is_active and is_owner:
            active_badged_owners = await self._user_repository.count_active_badged_owners(
                session, clinic_id=clinic_id
            )
            if active_badged_owners <= 1:
                raise BusinessException(
                    code=ErrorCode.LAST_BADGED_OWNER_PROTECTED,
                    message_key="errors.staff.lastBadgedOwnerProtected",
                    status_code=400,
                )

        old_hints = await self._user_credential_repository.delete_for_user(
            session,
            user_id=user.id,
            credential_type=CredentialType.STAFF_BADGE,
        )
        overrides = await self._override_repository.list_by_user_id(session, user.id)
        detail = build_staff_detail_dto(
            user=user,
            roles=roles,
            overrides=overrides,
            badge_display_hint=None,
            actor_permissions=actor_permissions,
        )
        return UnbindBadgeResult(
            staff=detail,
            target_is_clinic_owner=is_owner,
            old_display_hint=old_hints[0] if old_hints else current_badge.display_hint,
        )
