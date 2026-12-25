from medhub_api.common.enums.clinic_role import ClinicRole
from medhub_api.common.enums.error_code import ErrorCode
from medhub_api.common.exceptions.business_exception import BusinessException
from medhub_api.common.security.auth_context import AuthContext
from medhub_api.modules.staff.dto.staff_management_dto import StaffListResponseDto
from medhub_api.modules.staff.services.queries.staff_query_service import StaffQueryService


class ListStaffQueryUseCase:
    """分頁搜尋本診所員工清單（含 E2 唯讀保護旗標，對齊 API #8、D-10）。"""

    def __init__(self, staff_query_service: StaffQueryService) -> None:
        self._staff_query_service = staff_query_service

    async def execute(
        self,
        auth_context: AuthContext,
        *,
        keyword: str | None = None,
        role: ClinicRole | None = None,
        is_active: bool | None = None,
        has_bound_badge: bool | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> StaffListResponseDto:
        if auth_context.clinic_id is None:
            raise BusinessException(
                code=ErrorCode.FORBIDDEN,
                message_key="errors.auth.forbidden",
                status_code=403,
            )

        # 1. 依診所隔離與篩選分頁條件批次查詢員工、角色、綁卡末 4 碼與覆寫計數
        return await self._staff_query_service.list_staff(
            clinic_id=auth_context.clinic_id,
            actor_permissions=auth_context.permissions,
            keyword=keyword,
            role=role,
            is_active=is_active,
            has_bound_badge=has_bound_badge,
            page=page,
            page_size=page_size,
        )
