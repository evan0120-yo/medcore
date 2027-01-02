from datetime import date
from uuid import UUID

from medhub_api.common.enums.error_code import ErrorCode
from medhub_api.common.exceptions.business_exception import BusinessException
from medhub_api.common.security.auth_context import AuthContext
from medhub_api.modules.schedule.dto.schedule_dto import ClinicSessionListResponseDto
from medhub_api.modules.schedule.enums.schedule_enums import SessionStatus
from medhub_api.modules.schedule.services.queries.schedule_query_service import (
    ScheduleQueryService,
    validate_date_range,
)


class ListSessionsUseCase:
    """查詢門診診次清單流程（含 90 天日期跨距防衛與歷史快照回傳，對齊 02_02 API #14）。"""

    def __init__(self, schedule_query_service: ScheduleQueryService) -> None:
        self._schedule_query_service = schedule_query_service

    async def execute(
        self,
        auth_context: AuthContext,
        *,
        start_date: date,
        end_date: date,
        room_id: UUID | None = None,
        practitioner_id: UUID | None = None,
        status: SessionStatus | None = None,
    ) -> ClinicSessionListResponseDto:
        # 1. 防衛性檢查診所歸屬
        if auth_context.clinic_id is None:
            raise BusinessException(
                code=ErrorCode.FORBIDDEN,
                message_key="errors.auth.forbidden",
                status_code=403,
            )

        # 2. 檢核日期區間合法（endDate >= startDate 且跨距 <= 90 天）
        validate_date_range(start_date, end_date)

        # 3. 依篩選條件查詢診次並直接回傳全部歷史快照欄位與狀態
        return await self._schedule_query_service.list_sessions(
            clinic_id=auth_context.clinic_id,
            start_date=start_date,
            end_date=end_date,
            room_id=room_id,
            practitioner_id=practitioner_id,
            status=status,
        )
