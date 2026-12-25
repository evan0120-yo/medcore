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
from medhub_api.modules.clinic.use_cases.commands.lock_clinic_use_case import LockClinicUseCase
from medhub_api.modules.staff.dto.staff_management_dto import StaffDetailResponseDto
from medhub_api.modules.staff.services.commands.staff_command_service import StaffCommandService


class UnbindStaffBadgeUseCase:
    """掛失／解除員工卡綁定（1:1 對齊流程 4：FOR UPDATE＋E5 防鎖死＋立即清空可回收）。"""

    def __init__(
        self,
        uow: UnitOfWork,
        lock_clinic_use_case: LockClinicUseCase,
        staff_command_service: StaffCommandService,
        write_audit_log_use_case: WriteAuditLogUseCase,
    ) -> None:
        self._uow = uow
        self._lock_clinic_use_case = lock_clinic_use_case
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
            # 1. 交易首句呼叫 LockClinicUseCase（SELECT clinics FOR UPDATE）序列化保護 E4/E5 併發
            clinic = await self._lock_clinic_use_case.execute(
                auth_context.clinic_id,
                existing_session=session,
            )

            # 2. 驗證 E2、確有綁卡與 E5 防鎖死，並物理刪除 user_credentials 該列（原卡失效且實體卡可回收）
            result = await self._staff_command_service.unbind_badge(
                session,
                clinic_id=auth_context.clinic_id,
                actor_permissions=auth_context.permissions,
                target_user_id=user_id,
                allow_password_login=clinic.allow_password_login,
            )

            # 3. 同交易寫入 STAFF_BADGE_UNBOUND 稽核（僅記原 displayHint）
            await self._write_audit_log_use_case.execute(
                WriteAuditLogCommand(
                    clinic_id=auth_context.clinic_id,
                    actor_user_id=auth_context.user_id,
                    actor_scope=AuditActorScope.CLINIC,
                    actor_name_snapshot=auth_context.display_name,
                    event_type=AuditEventType.STAFF_BADGE_UNBOUND,
                    target_type="USER",
                    target_id=result.staff.id,
                    target_is_clinic_owner=result.target_is_clinic_owner,
                    before_data={"badgeDisplayHint": result.old_display_hint},
                    after_data={"badgeDisplayHint": None},
                ),
                existing_session=session,
            )

        # 4. 提交交易並回傳最新詳情
        return result.staff
