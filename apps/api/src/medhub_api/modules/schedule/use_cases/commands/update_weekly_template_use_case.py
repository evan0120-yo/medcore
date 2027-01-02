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
from medhub_api.modules.schedule.dto.schedule_dto import (
    UpdateWeeklyTemplateRequestDto,
    WeeklyScheduleTemplateMutationResponseDto,
)
from medhub_api.modules.schedule.services.commands.schedule_command_service import (
    ScheduleCommandService,
)


class UpdateWeeklyTemplateUseCase:
    """編輯／暫停／啟用每週固定門診範本規則流程（不動既有已開診次，對齊 02_02 API #11）。"""

    def __init__(
        self,
        uow: UnitOfWork,
        schedule_command_service: ScheduleCommandService,
        write_audit_log_use_case: WriteAuditLogUseCase,
    ) -> None:
        self._uow = uow
        self._schedule_command_service = schedule_command_service
        self._write_audit_log_use_case = write_audit_log_use_case

    async def execute(
        self,
        auth_context: AuthContext,
        template_id: UUID,
        payload: UpdateWeeklyTemplateRequestDto,
    ) -> WeeklyScheduleTemplateMutationResponseDto:
        # 1. 防衛性檢查診所歸屬
        if auth_context.clinic_id is None:
            raise BusinessException(
                code=ErrorCode.FORBIDDEN,
                message_key="errors.auth.forbidden",
                status_code=403,
            )

        # 2. 開啟單一 UnitOfWork 交易：驗證並更新週表規則
        async with self._uow.transaction(clinic_id=auth_context.clinic_id) as session:
            (
                result_dto,
                before_data,
                after_data,
            ) = await self._schedule_command_service.update_weekly_template(
                session,
                clinic_id=auth_context.clinic_id,
                template_id=template_id,
                payload=payload,
            )

            # 3. 同交易寫入 SCHEDULE_WEEKLY_TEMPLATE_UPDATED 安全稽核
            await self._write_audit_log_use_case.execute(
                WriteAuditLogCommand(
                    clinic_id=auth_context.clinic_id,
                    actor_user_id=auth_context.user_id,
                    actor_scope=AuditActorScope.CLINIC,
                    actor_name_snapshot=auth_context.display_name,
                    event_type=AuditEventType.SCHEDULE_WEEKLY_TEMPLATE_UPDATED,
                    target_type="WEEKLY_SCHEDULE_TEMPLATE",
                    target_id=result_dto.item.id,
                    target_is_clinic_owner=False,
                    before_data=before_data,
                    after_data=after_data,
                    metadata={
                        "dayOfWeek": result_dto.item.day_of_week,
                        "isActive": result_dto.item.is_active,
                    },
                ),
                existing_session=session,
            )

        # 4. 提交交易並回傳 200（含 practitionerOverlapWarnings）
        return result_dto
