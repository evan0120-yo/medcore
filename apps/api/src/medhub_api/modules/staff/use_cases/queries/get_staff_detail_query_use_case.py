from uuid import UUID

from medhub_api.common.enums.error_code import ErrorCode
from medhub_api.common.exceptions.business_exception import BusinessException
from medhub_api.common.security.auth_context import AuthContext
from medhub_api.modules.staff.dto.staff_management_dto import StaffDetailResponseDto
from medhub_api.modules.staff.services.queries.staff_query_service import StaffQueryService


class GetStaffDetailQueryUseCase:
    """取得單一員工完整詳情（含 6 預置擴充欄、個人覆寫與生效權限，對齊 API #9）。"""

    def __init__(self, staff_query_service: StaffQueryService) -> None:
        self._staff_query_service = staff_query_service

    async def execute(
        self,
        auth_context: AuthContext,
        *,
        user_id: UUID,
    ) -> StaffDetailResponseDto:
        if auth_context.clinic_id is None:
            raise BusinessException(
                code=ErrorCode.FORBIDDEN,
                message_key="errors.auth.forbidden",
                status_code=403,
            )

        # 1. 嚴格依 clinic_id ＋ user_id 查詢本診所員工完整詳情與 Hybrid RBAC 狀態
        return await self._staff_query_service.get_staff_detail(
            clinic_id=auth_context.clinic_id,
            user_id=user_id,
            actor_permissions=auth_context.permissions,
        )
