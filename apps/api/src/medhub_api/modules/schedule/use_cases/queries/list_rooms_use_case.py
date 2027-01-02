from medhub_api.common.enums.error_code import ErrorCode
from medhub_api.common.exceptions.business_exception import BusinessException
from medhub_api.common.security.auth_context import AuthContext
from medhub_api.modules.schedule.dto.schedule_dto import ClinicRoomListResponseDto
from medhub_api.modules.schedule.services.queries.schedule_query_service import (
    ScheduleQueryService,
)


class ListRoomsUseCase:
    """查詢本診所診間清單流程（對齊 02_02 開發文件 API #01）。"""

    def __init__(self, schedule_query_service: ScheduleQueryService) -> None:
        self._schedule_query_service = schedule_query_service

    async def execute(
        self,
        auth_context: AuthContext,
        *,
        include_inactive: bool = True,
    ) -> ClinicRoomListResponseDto:
        # 1. 防衛性檢查診所歸屬
        if auth_context.clinic_id is None:
            raise BusinessException(
                code=ErrorCode.FORBIDDEN,
                message_key="errors.auth.forbidden",
                status_code=403,
            )

        # 2. 依 sort_order ASC, created_at ASC 查詢本診所診間並回傳
        return await self._schedule_query_service.list_rooms(
            clinic_id=auth_context.clinic_id,
            include_inactive=include_inactive,
        )
