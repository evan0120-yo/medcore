from medhub_api.modules.auth.dto.auth_dto import LoginOptionsResponseDto
from medhub_api.modules.clinic.services.queries.clinic_query_service import ClinicQueryService


class GetLoginOptionsQueryUseCase:
    """取得診所公開登入選項與預設語系（對齊 API #1、01_02/D-10）。"""

    def __init__(self, clinic_query_service: ClinicQueryService) -> None:
        self._clinic_query_service = clinic_query_service

    async def execute(self) -> LoginOptionsResponseDto:
        # 1. 查詢單診所公開顯示名稱、預設語系與雙軌登入開關
        clinic = await self._clinic_query_service.get_default_clinic()

        # 2. 回傳非敏感公開登入設定
        return LoginOptionsResponseDto(
            clinic_id=clinic.id,
            clinic_name=clinic.name,
            default_locale=clinic.default_locale,
            allow_password_login=clinic.allow_password_login,
            allow_badge_login=clinic.allow_badge_login,
        )
