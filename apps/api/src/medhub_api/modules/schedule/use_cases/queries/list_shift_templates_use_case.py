from medhub_api.common.db.unit_of_work import UnitOfWork
from medhub_api.common.enums.error_code import ErrorCode
from medhub_api.common.exceptions.business_exception import BusinessException
from medhub_api.common.security.auth_context import AuthContext
from medhub_api.modules.clinic.use_cases.commands.lock_clinic_use_case import LockClinicUseCase
from medhub_api.modules.schedule.dto.schedule_dto import ShiftTemplateListResponseDto
from medhub_api.modules.schedule.services.commands.schedule_command_service import (
    ScheduleCommandService,
)
from medhub_api.modules.schedule.services.queries.schedule_query_service import (
    ScheduleQueryService,
)


class ListShiftTemplatesUseCase:
    """查詢動態班別清單與半開區間交錯群組流程（全新診所首次查詢自動冪等初始化三班，對齊 02_02 API #04）。"""

    def __init__(
        self,
        uow: UnitOfWork,
        lock_clinic_use_case: LockClinicUseCase,
        schedule_query_service: ScheduleQueryService,
        schedule_command_service: ScheduleCommandService,
    ) -> None:
        self._uow = uow
        self._lock_clinic_use_case = lock_clinic_use_case
        self._schedule_query_service = schedule_query_service
        self._schedule_command_service = schedule_command_service

    async def execute(
        self,
        auth_context: AuthContext,
        *,
        include_inactive: bool = True,
    ) -> ShiftTemplateListResponseDto:
        # 1. 防衛性檢查診所歸屬
        if auth_context.clinic_id is None:
            raise BusinessException(
                code=ErrorCode.FORBIDDEN,
                message_key="errors.auth.forbidden",
                status_code=403,
            )

        # 2. 若本診所全表尚無任何班別（含已停用 == 0），於診所排他鎖下冪等補建早／午／晚三段預設範本
        total_count = await self._schedule_query_service.count_all_shift_templates(
            clinic_id=auth_context.clinic_id
        )
        if total_count == 0:
            async with self._uow.transaction(clinic_id=auth_context.clinic_id) as session:
                await self._lock_clinic_use_case.execute(
                    auth_context.clinic_id, existing_session=session
                )
                await self._schedule_command_service.ensure_default_shift_templates(
                    session, clinic_id=auth_context.clinic_id
                )

        # 3. 查詢班別清單並以半開區間 [start, end) 運算 hasOverlaps 與 overlapGroups 回傳
        return await self._schedule_query_service.list_shift_templates(
            clinic_id=auth_context.clinic_id,
            include_inactive=include_inactive,
        )
