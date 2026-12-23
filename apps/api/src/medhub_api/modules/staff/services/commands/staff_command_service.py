from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from medhub_api.common.enums.account_scope import AccountScope
from medhub_api.common.enums.clinic_role import ClinicRole
from medhub_api.common.enums.error_code import ErrorCode
from medhub_api.common.enums.locale import Locale
from medhub_api.common.exceptions.business_exception import BusinessException
from medhub_api.modules.staff.dto.staff_dto import (
    ClinicOwnerSummaryDto,
    CreateClinicOwnerCommand,
    ResetOwnerPasswordForRescueCommand,
    StaffAuthSnapshotDto,
    UpdateUserLocaleCommand,
    UpdateUserPasswordCommand,
)
from medhub_api.modules.staff.repositories.user_credential_repository import (
    UserCredentialRepository,
)
from medhub_api.modules.staff.repositories.user_repository import UserRepository
from medhub_api.modules.staff.repositories.user_role_repository import UserRoleRepository
from medhub_api.modules.staff.services.queries.staff_query_service import normalize_email


class StaffCommandService:
    """staff Boundary 內部寫入規則與狀態操作服務（僅供本模組 CommandUseCase 呼叫）。"""

    def __init__(
        self,
        user_repository: UserRepository,
        user_role_repository: UserRoleRepository,
        user_credential_repository: UserCredentialRepository,
    ) -> None:
        self._user_repository = user_repository
        self._user_role_repository = user_role_repository
        self._user_credential_repository = user_credential_repository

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
