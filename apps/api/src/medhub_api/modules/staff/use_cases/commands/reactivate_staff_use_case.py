from uuid import UUID

from medhub_api.common.db.unit_of_work import UnitOfWork
from medhub_api.common.enums.error_code import ErrorCode
from medhub_api.common.exceptions.business_exception import BusinessException
from medhub_api.common.security.auth_context import AuthContext
from medhub_api.modules.audit.dto.audit_log_dto import WriteAuditLogCommand
from medhub_api.modules.audit.enums.audit_event_type import AuditActorScope, AuditEventType
from medhub_api.modules.audit.use_cases.commands.write_audit_log_use_case import (
    WriteAuditLogUseCase,
)
from medhub_api.modules.staff.dto.staff_management_dto import StaffDetailResponseDto
from medhub_api.modules.staff.services.commands.staff_command_service import StaffCommandService


class ReactivateStaffUseCase:
    """重新啟用已停用員工帳號（維持未綁卡須重綁，對齊 API #13）。"""

    def __init__(
        self,
        uow: UnitOfWork,
        staff_command_service: StaffCommandService,
        write_audit_log_use_case: WriteAuditLogUseCase,
    ) -> None:
        self._uow = uow
        self._staff_command_service = staff_command_service
        self._write_audit_log_use_case = write_audit_log_use_case

    async def execute(
        self,
        auth_context: AuthContext,
        *,
        user_id: UUID,
    ) -> StaffDetailResponseDto:
        if auth_context.clinic_id is None:
            raise BusinessException(
                code=ErrorCode.FORBIDDEN,
                message_key="errors.auth.forbidden",
                status_code=403,
            )

        async with self._uow.transaction(clinic_id=auth_context.clinic_id) as session:
            # 1. 驗證目標存在、E2 權限與目前為停用狀態，設為 is_active=True（維持未綁卡）
            detail, is_owner = await self._staff_command_service.reactivate_staff(
                session,
                clinic_id=auth_context.clinic_id,
                actor_permissions=auth_context.permissions,
                target_user_id=user_id,
            )

            # 2. 同交易寫入 STAFF_REACTIVATED 安全稽核
            await self._write_audit_log_use_case.execute(
                WriteAuditLogCommand(
                    clinic_id=auth_context.clinic_id,
                    actor_user_id=auth_context.user_id,
                    actor_scope=AuditActorScope.CLINIC,
                    actor_name_snapshot=auth_context.display_name,
                    event_type=AuditEventType.STAFF_REACTIVATED,
                    target_type="USER",
                    target_id=detail.id,
                    target_is_clinic_owner=is_owner,
                    before_data={"isActive": False},
                    after_data={"isActive": True},
                ),
                existing_session=session,
            )

        # 3. 提交交易並回傳最新詳情
        return detail
