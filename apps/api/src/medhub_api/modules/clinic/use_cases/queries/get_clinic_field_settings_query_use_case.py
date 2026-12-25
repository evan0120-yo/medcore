from medhub_api.common.enums.error_code import ErrorCode
from medhub_api.common.exceptions.business_exception import BusinessException
from medhub_api.common.security.auth_context import AuthContext
from medhub_api.modules.clinic.dto.clinic_settings_dto import ClinicFieldSettingsResponseDto
from medhub_api.modules.clinic.services.queries.clinic_query_service import ClinicQueryService


class GetClinicFieldSettingsQueryUseCase:
    """查詢後台表單 10 個預置擴充欄位顯示／必填規則與核心鎖定 7 欄清單（API #3）。"""

    def __init__(self, clinic_query_service: ClinicQueryService) -> None:
        self._clinic_query_service = clinic_query_service

    async def execute(self, auth_context: AuthContext) -> ClinicFieldSettingsResponseDto:
        # 1. 依登入診所上下文查詢全部 10 項擴充欄位規則（缺列自動補預設）
        if auth_context.clinic_id is None:
            raise BusinessException(
                code=ErrorCode.FORBIDDEN,
                message_key="errors.auth.forbidden",
                status_code=403,
            )
        return await self._clinic_query_service.get_field_settings(auth_context.clinic_id)
