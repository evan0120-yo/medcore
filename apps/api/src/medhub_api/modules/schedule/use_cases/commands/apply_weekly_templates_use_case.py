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
    ApplyWeeklyTemplatesRequestDto,
    ApplyWeeklyTemplatesResponseDto,
)
from medhub_api.modules.schedule.services.commands.schedule_command_service import (
    ScheduleCommandService,
)
from medhub_api.modules.schedule.services.queries.schedule_query_service import (
    validate_date_range,
)


class ApplyWeeklyTemplatesUseCase:
    """週表範本一鍵冪等套用流程（1:1 對齊 02_02 開發文件流程 4、API #13、TC-029）。"""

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
        payload: ApplyWeeklyTemplatesRequestDto,
    ) -> ApplyWeeklyTemplatesResponseDto:
        # 1. 防衛性檢查診所歸屬並驗證日期區間（endDate >= startDate 且跨距 <= 90 天）
        if auth_context.clinic_id is None:
            raise BusinessException(
                code=ErrorCode.FORBIDDEN,
                message_key="errors.auth.forbidden",
                status_code=403,
            )
        validate_date_range(payload.start_date, payload.end_date)

        # 2. 開啟單一 UnitOfWork 交易並加診所排他鎖防併發重複套用
        async with self._uow.transaction(clinic_id=auth_context.clinic_id) as session:
            await self._lock_clinic_use_case.execute(
                auth_context.clinic_id, existing_session=session
            )

            # 3. 逐日冪等套用：停用／失格與同診間重疊安全跳過，其餘批量建立快照診次並蒐集軟提示
            (
                response_dto,
                audit_summary,
            ) = await self._schedule_command_service.apply_weekly_templates(
                session,
                clinic_id=auth_context.clinic_id,
                start_date=payload.start_date,
                end_date=payload.end_date,
            )

            # 4. 同交易寫入 SCHEDULE_WEEKLY_TEMPLATE_APPLIED 安全稽核（含建立數與跳過數摘要）
            await self._write_audit_log_use_case.execute(
                WriteAuditLogCommand(
                    clinic_id=auth_context.clinic_id,
                    actor_user_id=auth_context.user_id,
                    actor_scope=AuditActorScope.CLINIC,
                    actor_name_snapshot=auth_context.display_name,
                    event_type=AuditEventType.SCHEDULE_WEEKLY_TEMPLATE_APPLIED,
                    target_type="WEEKLY_SCHEDULE_APPLY",
                    target_id=auth_context.clinic_id,
                    target_is_clinic_owner=False,
                    before_data=None,
                    after_data=audit_summary,
                    metadata=audit_summary,
                ),
                existing_session=session,
            )

        # 5. 提交交易並回傳 200 完整套用摘要 DTO
        return response_dto
