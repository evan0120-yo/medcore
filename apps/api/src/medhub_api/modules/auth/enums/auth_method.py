from enum import StrEnum


class AuthMethod(StrEnum):
    """登入認證方式列舉（雙軌認證：帳密或員工卡純刷卡）。"""

    PASSWORD = "PASSWORD"
    STAFF_BADGE = "STAFF_BADGE"
