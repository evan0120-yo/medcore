from medhub_api.common.enums.error_code import ErrorCode
from medhub_api.common.exceptions.business_exception import BusinessException
from medhub_api.common.security.auth_context import AuthContext
from medhub_api.modules.schedule.dto.schedule_dto import (
    SchedulablePractitionerItemDto,
    SchedulablePractitionerListResponseDto,
)
from medhub_api.modules.staff.services.queries.staff_query_service import StaffQueryService


class ListPractitionersUseCase:
    """查詢本診所可擔任開診主診人員之啟用員工清單流程（能力 ENCOUNTER_WRITE 驅動，對齊 02_02 API #08）。"""

    def __init__(self, staff_query_service: StaffQueryService) -> None:
        self._staff_query_service = staff_query_service

    async def execute(
        self,
        auth_context: AuthContext,
    ) -> SchedulablePractitionerListResponseDto:
        # 1. 防衛性檢查診所歸屬
        if auth_context.clinic_id is None:
            raise BusinessException(
                code=ErrorCode.FORBIDDEN,
                message_key="errors.auth.forbidden",
                status_code=403,
            )

        # 2. 跨 Boundary 唯讀呼叫 StaffQueryService 篩選啟用且具 ENCOUNTER_WRITE 之員工
        practitioners = await self._staff_query_service.list_schedulable_practitioners(
            clinic_id=auth_context.clinic_id
        )
        return SchedulablePractitionerListResponseDto(
            items=[
                SchedulablePractitionerItemDto(
                    id=item.id,
                    display_name=item.display_name,
                    primary_role=item.primary_role,
                    roles=list(item.roles),
                    job_title=item.job_title,
                )
                for item in practitioners
            ]
        )
