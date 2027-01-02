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
    CreateShiftTemplateRequestDto,
    ShiftTemplateMutationResponseDto,
)
from medhub_api.modules.schedule.services.commands.schedule_command_service import (
    ScheduleCommandService,
)
from medhub_api.modules.schedule.services.queries.schedule_query_service import (
    validate_time_range,
)


class CreateShiftTemplateUseCase:
    """新增自訂動態班別時段與半開區間交錯優先序流程（1:1 對齊 02_02 開發文件流程 2、API #05）。"""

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
        payload: CreateShiftTemplateRequestDto,
    ) -> ShiftTemplateMutationResponseDto:
        # 1. 防衛性檢查診所歸屬並驗證當日時間區間 end_time > start_time
        if auth_context.clinic_id is None:
            raise BusinessException(
                code=ErrorCode.FORBIDDEN,
                message_key="errors.auth.forbidden",
                status_code=403,
            )
        validate_time_range(payload.start_time, payload.end_time)

        # 2. 開啟單一 UnitOfWork 交易並加診所排他鎖序列化班別交錯與同名檢查
        async with self._uow.transaction(clinic_id=auth_context.clinic_id) as session:
            await self._lock_clinic_use_case.execute(
                auth_context.clinic_id, existing_session=session
            )

            # 3. 驗證同名唯一、計算交錯組預設優先序（max+1）或防重複後寫入 shift_templates
            result_dto, after_data = await self._schedule_command_service.create_shift_template(
                session,
                clinic_id=auth_context.clinic_id,
                payload=payload,
            )

            # 4. 同交易寫入 SCHEDULE_SHIFT_TEMPLATE_CREATED 安全稽核
            await self._write_audit_log_use_case.execute(
                WriteAuditLogCommand(
                    clinic_id=auth_context.clinic_id,
                    actor_user_id=auth_context.user_id,
                    actor_scope=AuditActorScope.CLINIC,
                    actor_name_snapshot=auth_context.display_name,
                    event_type=AuditEventType.SCHEDULE_SHIFT_TEMPLATE_CREATED,
                    target_type="SHIFT_TEMPLATE",
                    target_id=result_dto.item.id,
                    target_is_clinic_owner=False,
                    before_data=None,
                    after_data=after_data,
                    metadata={"shiftName": result_dto.item.name},
                ),
                existing_session=session,
            )

        # 5. 提交交易並回傳 201（含最新 overlapGroups）
        return result_dto
