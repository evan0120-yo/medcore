from dataclasses import dataclass
from uuid import UUID

from medhub_api.common.db.unit_of_work import UnitOfWork
from medhub_api.common.enums.account_scope import AccountScope
from medhub_api.common.enums.clinic_role import ClinicRole
from medhub_api.common.enums.error_code import ErrorCode
from medhub_api.common.exceptions.business_exception import BusinessException
from medhub_api.common.security.auth_context import AuthContext
from medhub_api.common.security.password_hasher import PasswordHasher
from medhub_api.modules.audit.dto.audit_log_dto import WriteAuditLogCommand
from medhub_api.modules.audit.enums.audit_event_type import AuditActorScope, AuditEventType
from medhub_api.modules.audit.use_cases.commands.write_audit_log_use_case import (
    WriteAuditLogUseCase,
)
from medhub_api.modules.auth.use_cases.commands.revoke_all_user_sessions_use_case import (
    RevokeAllUserSessionsUseCase,
)
from medhub_api.modules.clinic.services.queries.clinic_query_service import ClinicQueryService
from medhub_api.modules.platform.dto.platform_dto import RescueClinicOwnerResponseDto
from medhub_api.modules.platform.services.commands.platform_command_service import (
    PlatformCommandService,
)
from medhub_api.modules.staff.dto.staff_dto import ResetOwnerPasswordForRescueCommand
from medhub_api.modules.staff.services.queries.staff_query_service import StaffQueryService
from medhub_api.modules.staff.use_cases.commands.reset_owner_password_for_rescue_use_case import (
    ResetOwnerPasswordForRescueUseCase,
)


@dataclass(frozen=True, slots=True)
class PlatformRescueClinicOwnerCommand:
    auth_context: AuthContext
    target_user_id: UUID
    reason: str


class PlatformRescueClinicOwnerUseCase:
    """平台管理員 E6 緊急救援診所負責人流程（1:1 對齊 01_02 開發文件流程 5，對齊 D-15、D-20）。"""

    def __init__(
        self,
        uow: UnitOfWork,
        clinic_query_service: ClinicQueryService,
        staff_query_service: StaffQueryService,
        password_hasher: PasswordHasher,
        platform_command_service: PlatformCommandService,
        reset_owner_password_for_rescue_use_case: ResetOwnerPasswordForRescueUseCase,
        write_audit_log_use_case: WriteAuditLogUseCase,
        revoke_all_user_sessions_use_case: RevokeAllUserSessionsUseCase,
    ) -> None:
        self._uow = uow
        self._clinic_query_service = clinic_query_service
        self._staff_query_service = staff_query_service
        self._password_hasher = password_hasher
        self._platform_command_service = platform_command_service
        self._reset_owner_password_for_rescue_use_case = reset_owner_password_for_rescue_use_case
        self._write_audit_log_use_case = write_audit_log_use_case
        self._revoke_all_user_sessions_use_case = revoke_all_user_sessions_use_case

    async def execute(
        self, command: PlatformRescueClinicOwnerCommand
    ) -> RescueClinicOwnerResponseDto:
        reason = self._platform_command_service.normalize_rescue_reason(command.reason)

        # 1. 查詢預設單診所主檔與目標使用者，驗證目標屬本診所、具 CLINIC_OWNER 且 is_active==True
        clinic = await self._clinic_query_service.get_default_clinic()
        target_user = await self._staff_query_service.find_auth_snapshot_by_id(
            command.target_user_id
        )
        if (
            target_user is None
            or target_user.account_scope != AccountScope.CLINIC
            or target_user.clinic_id != clinic.id
            or not target_user.is_active
            or ClinicRole.CLINIC_OWNER not in target_user.roles
        ):
            raise BusinessException(
                code=ErrorCode.TARGET_NOT_ACTIVE_OWNER,
                message_key="errors.platform.targetNotActiveOwner",
                status_code=400,
            )

        # 2. 產生新 12 碼無混淆臨時密碼、計算 Argon2id 雜湊與 24 小時個人救援截止時間
        temporary_password = self._password_hasher.generate_temporary_password(length=12)
        password_hash = await self._password_hasher.hash_password(temporary_password)
        rescue_expires_at = self._platform_command_service.calculate_rescue_expiry()

        # 3. 開啟單一 UnitOfWork 交易：重設密碼、寫入救援期限與高敏感 PLATFORM_OWNER_RESCUED 稽核
        async with self._uow.transaction(clinic_id=clinic.id) as session:
            owner_summary = await self._reset_owner_password_for_rescue_use_case.execute(
                ResetOwnerPasswordForRescueCommand(
                    clinic_id=clinic.id,
                    user_id=target_user.id,
                    password_hash=password_hash,
                    rescue_expires_at=rescue_expires_at,
                ),
                existing_session=session,
            )
            await self._write_audit_log_use_case.execute(
                WriteAuditLogCommand(
                    clinic_id=clinic.id,
                    actor_user_id=command.auth_context.user_id,
                    actor_scope=AuditActorScope.PLATFORM,
                    actor_name_snapshot=command.auth_context.display_name,
                    event_type=AuditEventType.PLATFORM_OWNER_RESCUED,
                    target_type="USER",
                    target_id=target_user.id,
                    target_is_clinic_owner=True,
                    after_data={
                        "mustChangePassword": True,
                        "passwordRescueExpiresAt": rescue_expires_at.isoformat(),
                    },
                    metadata={
                        "reason": reason,
                        "rescueExpiresAt": rescue_expires_at.isoformat(),
                    },
                ),
                existing_session=session,
            )

        # 4. 交易提交後即時撤銷該負責人所有舊裝置 Redis Session（防遺失卡／舊工作階段濫用）
        await self._revoke_all_user_sessions_use_case.execute(target_user.id)

        # 5. 回傳負責人資料、僅顯示一次之 temporaryPassword 與 rescueExpiresAt
        return RescueClinicOwnerResponseDto(
            owner=self._platform_command_service.to_owner_dto(owner_summary),
            temporary_password=temporary_password,
            rescue_expires_at=rescue_expires_at,
        )
