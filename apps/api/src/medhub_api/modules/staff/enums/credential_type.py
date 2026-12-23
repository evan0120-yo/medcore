from enum import StrEnum


class CredentialType(StrEnum):
    """員工實體認證憑證類型（預留未來擴充衛福部醫事人員憑證 IC 卡等卡種，對齊 D-05）。"""

    STAFF_BADGE = "STAFF_BADGE"
