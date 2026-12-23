from datetime import UTC, datetime, timedelta

from medhub_api.common.config import Settings
from medhub_api.common.enums.error_code import ErrorCode
from medhub_api.common.exceptions.business_exception import BusinessException
from medhub_api.modules.platform.dto.platform_dto import PlatformClinicOwnerItemDto
from medhub_api.modules.platform.services.queries.platform_query_service import to_owner_item_dto
from medhub_api.modules.staff.dto.staff_dto import ClinicOwnerSummaryDto


class PlatformCommandService:
    """平台專區領域計算與規則驗證服務（E6 救援期限計算、救援原因檢核）。"""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings

    def normalize_rescue_reason(self, raw_reason: str) -> str:
        cleaned = raw_reason.strip()
        if not cleaned:
            raise BusinessException(
                code=ErrorCode.VALIDATION_ERROR,
                message_key="errors.common.validationFailed",
                status_code=400,
            )
        return cleaned

    def calculate_rescue_expiry(self) -> datetime:
        return datetime.now(UTC) + timedelta(hours=self._settings.rescue_password_window_hours)

    def to_owner_dto(self, summary: ClinicOwnerSummaryDto) -> PlatformClinicOwnerItemDto:
        return to_owner_item_dto(summary)
