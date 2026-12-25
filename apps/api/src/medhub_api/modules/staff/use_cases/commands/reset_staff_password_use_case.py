from uuid import UUID

from medhub_api.common.db.unit_of_work import UnitOfWork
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
from medhub_api.modules.staff.dto.staff_management_dto import ResetStaffPasswordResponseDto
from medhub_api.modules.staff.services.commands.staff_command_service import StaffCommandService


class ResetStaffPasswordUseCase:
    """重設員工一次性臨時密碼（任何登入模式皆允許＋同步撤銷舊 Session，對齊 API #14、D-11、D-12）。"""

    def __init__(
        self,
        uow: UnitOfWork,
        staff_command_service: StaffCommandService,
        password_hasher: PasswordHasher,
        write_audit_log_use_case: WriteAuditLogUseCase,
        revoke_all_user_sessions_use_case: RevokeAllUserSessionsUseCase,
    ) -> None:
        self._uow = uow
        self._staff_command_service = staff_command_service
        self._password_hasher = password_hasher
        self._write_audit_log_use_case = write_audit_log_use_case
        self._revoke_all_user_sessions_use_case = revoke_all_user_sessions_use_case

    async def execute(
        self,
        auth_context: AuthContext,
        *,
        user_id: UUID,
    ) -> ResetStaffPasswordResponseDto:
        if auth_context.clinic_id is None:
            raise BusinessException(
                code=ErrorCode.FORBIDDEN,
                message_key="errors.auth.forbidden",
                status_code=403,
            )

        # 1. 不限制診所登入模式（僅員工卡模式亦開放預發）：生成 12 碼無混淆臨時密碼並於 thread pool 計算 Argon2id
        temporary_password = self._password_hasher.generate_temporary_password()
        new_password_hash = await self._password_hasher.hash_password(temporary_password)

        # 2. 開啟單一交易驗證防自踢／E2／有效狀態，寫入新密碼雜湊與 must_change_password=True
        async with self._uow.transaction(clinic_id=auth_context.clinic_id) as session:
            is_owner = await self._staff_command_service.validate_and_reset_staff_password(
                session,
                clinic_id=auth_context.clinic_id,
                actor_user_id=auth_context.user_id,
                actor_permissions=auth_context.permissions,
                target_user_id=user_id,
                new_password_hash=new_password_hash,
            )

            # 3. 同交易寫入 STAFF_PASSWORD_RESET 稽核（絕不記明文密碼）
            await self._write_audit_log_use_case.execute(
                WriteAuditLogCommand(
                    clinic_id=auth_context.clinic_id,
                    actor_user_id=auth_context.user_id,
                    actor_scope=AuditActorScope.CLINIC,
                    actor_name_snapshot=auth_context.display_name,
                    event_type=AuditEventType.STAFF_PASSWORD_RESET,
                    target_type="USER",
                    target_id=user_id,
                    target_is_clinic_owner=is_owner,
                    after_data={"mustChangePassword": True},
                ),
                existing_session=session,
            )

        # 4. 交易提交後 0 秒撤銷該帳號所有既有裝置 Redis Session，回傳僅顯示一次之臨時密碼
        revoked_count = await self._revoke_all_user_sessions_use_case.execute(user_id)
        return ResetStaffPasswordResponseDto(
            user_id=user_id,
            temporary_password=temporary_password,
            revoked_session_count=revoked_count,
        )
