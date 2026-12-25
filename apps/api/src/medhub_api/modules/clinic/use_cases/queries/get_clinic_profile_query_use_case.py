from medhub_api.common.enums.error_code import ErrorCode
from medhub_api.common.exceptions.business_exception import BusinessException
from medhub_api.common.security.auth_context import AuthContext
from medhub_api.modules.clinic.dto.clinic_settings_dto import ClinicProfileResponseDto
from medhub_api.modules.clinic.services.queries.clinic_query_service import ClinicQueryService


class GetClinicProfileQueryUseCase:
    """查詢診所基本資料與診所端 4 欄規則（API #1）。"""

    def __init__(self, clinic_query_service: ClinicQueryService) -> None:
        self._clinic_query_service = clinic_query_service

    async def execute(self, auth_context: AuthContext) -> ClinicProfileResponseDto:
        # 1. 驗證診所上下文並取得診所主檔與診所端 4 欄顯示／必填規則
        if auth_context.clinic_id is None:
            raise BusinessException(
                code=ErrorCode.FORBIDDEN,
                message_key="errors.auth.forbidden",
                status_code=403,
            )
        return await self._clinic_query_service.get_clinic_profile(auth_context.clinic_id)
