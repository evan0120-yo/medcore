from medhub_api.common.db.unit_of_work import UnitOfWork
from medhub_api.common.enums.error_code import ErrorCode
from medhub_api.common.exceptions.business_exception import BusinessException
from medhub_api.common.security.auth_context import AuthContext
from medhub_api.modules.schedule.dto.schedule_dto import WeeklyScheduleTemplateListResponseDto
from medhub_api.modules.schedule.services.queries.schedule_query_service import (
    ScheduleQueryService,
)
from medhub_api.modules.staff.services.queries.staff_query_service import StaffQueryService


class ListWeeklyTemplatesUseCase:
    """查詢每週固定門診表範本並附帶關聯啟用現況與 hasInactiveReference 警示（對齊 02_02 API #09）。"""

    def __init__(
        self,
        uow: UnitOfWork,
        schedule_query_service: ScheduleQueryService,
        staff_query_service: StaffQueryService,
    ) -> None:
        self._uow = uow
        self._schedule_query_service = schedule_query_service
        self._staff_query_service = staff_query_service

    async def execute(
        self,
        auth_context: AuthContext,
    ) -> WeeklyScheduleTemplateListResponseDto:
        # 1. 防衛性檢查診所歸屬
        if auth_context.clinic_id is None:
            raise BusinessException(
                code=ErrorCode.FORBIDDEN,
                message_key="errors.auth.forbidden",
                status_code=403,
            )

        # 2. 同讀取工作階段載入本診所週表規則、診間、班別與跨 Boundary 主診人員啟用／資格狀態
        async with self._uow.read_session(clinic_id=auth_context.clinic_id) as session:
            (
                templates,
                rooms_map,
                shifts_map,
            ) = await self._schedule_query_service.load_weekly_templates_raw(
                clinic_id=auth_context.clinic_id,
                session=session,
            )
            practitioner_statuses = (
                await self._staff_query_service.list_practitioner_statuses_by_ids(
                    clinic_id=auth_context.clinic_id,
                    user_ids=[item.practitioner_id for item in templates],
                    session=session,
                )
            )

        # 3. 排序組裝並回傳含 hasInactiveReference 之清單
        return self._schedule_query_service.assemble_weekly_template_list(
            templates=templates,
            rooms_map=rooms_map,
            shifts_map=shifts_map,
            practitioner_statuses=practitioner_statuses,
        )
