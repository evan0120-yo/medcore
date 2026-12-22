from enum import StrEnum


class ErrorCode(StrEnum):
    """全專案統一錯誤碼列舉（後續各業務包依需求持續擴充）。"""

    VALIDATION_ERROR = "VALIDATION_ERROR"
    RESOURCE_NOT_FOUND = "RESOURCE_NOT_FOUND"
    INTERNAL_SERVER_ERROR = "INTERNAL_SERVER_ERROR"
