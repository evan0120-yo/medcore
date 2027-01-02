from datetime import date, datetime, timedelta
from uuid import UUID

from medhub_api.common.enums.error_code import ErrorCode
from medhub_api.common.exceptions.business_exception import BusinessException
from medhub_api.common.security.auth_context import AuthContext
from medhub_api.modules.registration.dto.registration_dto import RegistrationSessionListResponseDto
from medhub_api.modules.registration.services.queries.registration_query_service import (
    RegistrationQueryService,
    validate_registration_date_range,
)
from medhub_api.modules.schedule.enums.schedule_enums import TAIPEI_TZ, SessionStatus
from medhub_api.modules.schedule.services.queries.schedule_query_service import (
    ScheduleQueryService,
)


class ListRegistrationSessionsQueryUseCase:
    """掛號用診次即時名額摘要查詢流程（對齊 02_03 API #3、D-08、D-11）。"""

    def __init__(
        self,
        schedule_query_service: ScheduleQueryService,
        registration_query_service: RegistrationQueryService,
    ) -> None:
        self._schedule_query_service = schedule_query_service
        self._registration_query_service = registration_query_service

    async def execute(
        self,
        auth_context: AuthContext,
        *,
        start_date: date | None = None,
        end_date: date | None = None,
        room_id: UUID | None = None,
        practitioner_id: UUID | None = None,
        status: SessionStatus | None = None,
    ) -> RegistrationSessionListResponseDto:
        # 1. 防衛性檢查診所歸屬並補齊台北今日～+7 天預設區間，檢核 <= 90 天防呆
        if auth_context.clinic_id is None:
            raise BusinessException(
                code=ErrorCode.FORBIDDEN,
                message_key="errors.auth.forbidden",
                status_code=403,
            )
        today = datetime.now(TAIPEI_TZ).date()
        resolved_start = start_date or today
        resolved_end = end_date or (resolved_start + timedelta(days=7))
        validate_registration_date_range(resolved_start, resolved_end)

        # 2. 跨 Boundary 唯讀透過 ScheduleQueryService.list_sessions 載入診次快照
        sessions_resp = await self._schedule_query_service.list_sessions(
            clinic_id=auth_context.clinic_id,
            start_date=resolved_start,
            end_date=resolved_end,
            room_id=room_id,
            practitioner_id=practitioner_id,
            status=status,
        )

        # 3. 單次 GROUP BY 聚合各診次即時有效人數、剩餘名額與狀態計數並回傳 200
        return await self._registration_query_service.enrich_sessions_with_stats(
            clinic_id=auth_context.clinic_id,
            sessions=sessions_resp.items,
        )
