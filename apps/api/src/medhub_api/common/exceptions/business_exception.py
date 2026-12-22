from medhub_api.common.dto.error_response_dto import ValidationErrorItemDto
from medhub_api.common.enums.error_code import ErrorCode


class BusinessException(Exception):
    """全專案統一業務例外，交由全域 Exception Handler 轉為標準 ErrorResponseDto（對齊 D-08）。"""

    def __init__(
        self,
        code: ErrorCode,
        message_key: str,
        *,
        status_code: int = 400,
        details: list[ValidationErrorItemDto] | dict[str, object] | None = None,
    ) -> None:
        super().__init__(message_key)
        self.code = code
        self.message_key = message_key
        self.status_code = status_code
        self.details = details
