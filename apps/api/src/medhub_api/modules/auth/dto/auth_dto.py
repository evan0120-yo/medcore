from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from pydantic import ConfigDict, Field
from pydantic.alias_generators import to_camel

from medhub_api.common.dto.base_dto import BaseDto
from medhub_api.common.enums.account_scope import AccountScope
from medhub_api.common.enums.clinic_role import ClinicRole
from medhub_api.common.enums.locale import Locale
from medhub_api.common.security.permissions import Permission
from medhub_api.modules.auth.enums.auth_method import AuthMethod


class _PasswordInputBaseDto(BaseDto):
    """含密碼欄位之請求 DTO 基底：保留密碼原始空白字元不被自動裁切。"""

    model_config = ConfigDict(
        alias_generator=to_camel,
        populate_by_name=True,
        from_attributes=True,
        str_strip_whitespace=False,
    )


class LoginOptionsResponseDto(BaseDto):
    """診所公開登入選項與預設語系回應 DTO（對齊 D-10）。"""

    clinic_id: UUID
    clinic_name: str
    default_locale: Locale
    allow_password_login: bool
    allow_badge_login: bool


class PasswordLoginRequestDto(_PasswordInputBaseDto):
    """診所帳號密碼登入請求 DTO。"""

    email: str = Field(min_length=3, max_length=255)
    password: str = Field(min_length=1, max_length=256)


class BadgeLoginRequestDto(BaseDto):
    """診所員工卡純刷卡登入請求 DTO。"""

    badge_code: str = Field(min_length=1, max_length=128)


class CurrentUserResponseDto(BaseDto):
    """目前登入者完整資訊、權限上下文與語系優先序回應 DTO（對齊 D-22）。"""

    id: UUID
    account_scope: AccountScope
    clinic_id: UUID | None
    clinic_name: str | None
    email: str
    display_name: str
    roles: list[ClinicRole]
    permissions: list[Permission]
    must_change_password: bool
    preferred_locale: Locale | None
    clinic_default_locale: Locale
    effective_locale: Locale
    has_bound_badge: bool
    badge_display_hint: str | None
    is_using_rescue_channel: bool
    medical_license_number: str | None = None
    controlled_drug_license_number: str | None = None
    job_title: str | None = None
    employee_code: str | None = None
    phone: str | None = None


class MessageResponseDto(BaseDto):
    """單純成功確認回應 DTO。"""

    ok: bool = True


class LogoutAllResponseDto(BaseDto):
    """一鍵登出全部裝置回應 DTO（對齊 D-24）。"""

    ok: bool = True
    revoked_count: int


class ChangePasswordRequestDto(_PasswordInputBaseDto):
    """自行／首次強制修改密碼請求 DTO（不於 Schema 層阻擋短密碼，由 UseCase 回明確 PASSWORD_TOO_SHORT）。"""

    current_password: str = Field(min_length=1, max_length=256)
    new_password: str = Field(min_length=1, max_length=256)


class UpdateLocaleRequestDto(BaseDto):
    """個人介面語系偏好更新請求 DTO（對齊 D-28）。"""

    locale: Locale


class UpdateLocaleResponseDto(BaseDto):
    """個人介面語系偏好更新回應 DTO。"""

    preferred_locale: Locale
    effective_locale: Locale


@dataclass(frozen=True, slots=True)
class SessionRecordDto:
    """Redis 儲存之工作階段結構（對齊 01_02 開發文件 §4）。"""

    session_id: str
    user_id: UUID
    account_scope: AccountScope
    clinic_id: UUID | None
    auth_method: AuthMethod
    used_rescue_channel: bool
    created_at: datetime


@dataclass(frozen=True, slots=True)
class CreateSessionCommand:
    """建立新 Redis Session 命令（供跨 Boundary 如 platform 登入呼叫）。"""

    user_id: UUID
    account_scope: AccountScope
    clinic_id: UUID | None
    auth_method: AuthMethod
    used_rescue_channel: bool = False


@dataclass(frozen=True, slots=True)
class AuthLoginResultDto:
    """登入或改密輪換後回傳給 Controller 寫入 Cookie 之內部結果。"""

    user: CurrentUserResponseDto
    session_id: str
