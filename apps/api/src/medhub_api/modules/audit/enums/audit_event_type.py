from enum import StrEnum


class AuditActorScope(StrEnum):
    """稽核操作者來源層級（匿名涵蓋登入失敗且查無帳號情境）。"""

    PLATFORM = "PLATFORM"
    CLINIC = "CLINIC"
    ANONYMOUS = "ANONYMOUS"


class AuditEventType(StrEnum):
    """安全稽核事件類型（01_02 範圍，預留 01_03 擴充高權限政策與員工異動事件）。"""

    # 平台操作（高敏感，僅診所負責人可見）
    PLATFORM_OWNER_CREATED = "PLATFORM_OWNER_CREATED"
    PLATFORM_OWNER_RESCUED = "PLATFORM_OWNER_RESCUED"

    # 認證與工作階段
    LOGIN_SUCCEEDED = "LOGIN_SUCCEEDED"
    LOGIN_FAILED = "LOGIN_FAILED"
    LOGOUT = "LOGOUT"
    LOGOUT_ALL_DEVICES = "LOGOUT_ALL_DEVICES"

    # 密碼與個人安全設定
    PASSWORD_CHANGED = "PASSWORD_CHANGED"
    LOCALE_UPDATED = "LOCALE_UPDATED"


# 僅診所負責人可查閱之高敏感平台與政策事件清單（管理員於 SQL WHERE 強制排除，對齊 D-16）
OWNER_ONLY_AUDIT_EVENT_TYPES: frozenset[str] = frozenset(
    {
        AuditEventType.PLATFORM_OWNER_CREATED.value,
        AuditEventType.PLATFORM_OWNER_RESCUED.value,
        "CLINIC_POLICY_UPDATED",
    }
)
