from enum import StrEnum


class AccountScope(StrEnum):
    """帳號歸屬層級：嚴格區隔平台管理員（PLATFORM）與診所層帳號（CLINIC）。"""

    PLATFORM = "PLATFORM"
    CLINIC = "CLINIC"
