from uuid import UUID

from medhub_api.common.dto.base_dto import BaseDto
from medhub_api.common.enums.locale import Locale


class ClinicSummaryDto(BaseDto):
    """診所公開與登入政策摘要 DTO（供跨 Boundary 唯讀查詢使用）。"""

    id: UUID
    name: str
    default_locale: Locale
    allow_password_login: bool
    allow_badge_login: bool
