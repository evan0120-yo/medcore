from uuid import UUID

from medhub_api.common.enums.error_code import ErrorCode
from medhub_api.common.exceptions.business_exception import BusinessException
from medhub_api.common.security.auth_context import AuthContext
from medhub_api.modules.registration.dto.registration_dto import RegistrationDetailResponseDto
from medhub_api.modules.registration.services.queries.registration_query_service import (
    RegistrationQueryService,
)


class GetRegistrationDetailQueryUseCase:
    """單筆掛號詳情、改掛歷史軌跡與能力顯隱旗標查詢流程（對齊 02_03 API #5、TC-017）。"""

    def __init__(self, registration_query_service: RegistrationQueryService) -> None:
        self._registration_query_service = registration_query_service

    async def execute(
        self,
        auth_context: AuthContext,
        registration_id: UUID,
    ) -> RegistrationDetailResponseDto:
        # 1. 防衛性檢查診所歸屬
        if auth_context.clinic_id is None:
            raise BusinessException(
                code=ErrorCode.FORBIDDEN,
                message_key="errors.auth.forbidden",
                status_code=403,
            )

        # 2. 查詢單筆掛號詳情、時間倒序改掛軌跡與前端能力顯隱旗標（跨診所或查無拋 404）
        return await self._registration_query_service.get_registration_detail(
            clinic_id=auth_context.clinic_id,
            registration_id=registration_id,
            auth_context=auth_context,
        )
