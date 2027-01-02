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
from medhub_api.modules.schedule.dto.schedule_dto import (
    ShiftTemplateListResponseDto,
    UpdateShiftOverlapPrioritiesRequestDto,
)
from medhub_api.modules.schedule.services.commands.schedule_command_service import (
    ScheduleCommandService,
)


class UpdateShiftOverlapPrioritiesUseCase:
    """批次原子更新交錯班別派單優先序流程（支援 1 ↔ 2 一鍵互換，對齊 02_02 API #07）。"""

    def __init__(
        self,
        uow: UnitOfWork,
        lock_clinic_use_case: LockClinicUseCase,
        schedule_command_service: ScheduleCommandService,
        write_audit_log_use_case: WriteAuditLogUseCase,
    ) -> None:
        self._uow = uow
        self._lock_clinic_use_case = lock_clinic_use_case
        self._schedule_command_service = schedule_command_service
        self._write_audit_log_use_case = write_audit_log_use_case

    async def execute(
        self,
        auth_context: AuthContext,
        payload: UpdateShiftOverlapPrioritiesRequestDto,
    ) -> ShiftTemplateListResponseDto:
        # 1. 防衛性檢查診所歸屬
        if auth_context.clinic_id is None:
            raise BusinessException(
                code=ErrorCode.FORBIDDEN,
                message_key="errors.auth.forbidden",
                status_code=403,
            )

        # 2. 開啟單一 UnitOfWork 交易並加診所排他鎖
        async with self._uow.transaction(clinic_id=auth_context.clinic_id) as session:
            await self._lock_clinic_use_case.execute(
                auth_context.clinic_id, existing_session=session
            )

            # 3. 驗證全部目標班別歸屬與更新後交錯群組零同值，批次寫入 overlap_priority
            (
                result_dto,
                before_data,
                after_data,
            ) = await self._schedule_command_service.update_overlap_priorities(
                session,
                clinic_id=auth_context.clinic_id,
                payload=payload,
            )

            # 4. 同交易寫入 SCHEDULE_SHIFT_TEMPLATE_UPDATED 安全稽核
            await self._write_audit_log_use_case.execute(
                WriteAuditLogCommand(
                    clinic_id=auth_context.clinic_id,
                    actor_user_id=auth_context.user_id,
                    actor_scope=AuditActorScope.CLINIC,
                    actor_name_snapshot=auth_context.display_name,
                    event_type=AuditEventType.SCHEDULE_SHIFT_TEMPLATE_UPDATED,
                    target_type="SHIFT_TEMPLATE_OVERLAP_PRIORITIES",
                    target_id=auth_context.clinic_id,
                    target_is_clinic_owner=False,
                    before_data=before_data,
                    after_data=after_data,
                    metadata={"updatedCount": len(payload.items)},
                ),
                existing_session=session,
            )

        # 5. 提交交易並回傳 200 ShiftTemplateListResponseDto
        return result_dto
