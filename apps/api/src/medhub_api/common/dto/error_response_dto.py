from medhub_api.common.dto.base_dto import BaseDto
from medhub_api.common.enums.error_code import ErrorCode


class ValidationErrorItemDto(BaseDto):
    """欄位級請求驗證錯誤明細。"""

    field: str
    reason: str
    type: str


class ErrorResponseDto(BaseDto):
    """全專案統一 API 錯誤回應外框（對齊 CodingStyle規範.md §5.2）。"""

    code: ErrorCode
    message_key: str
    details: list[ValidationErrorItemDto] | dict[str, object] | None = None
    trace_id: str
