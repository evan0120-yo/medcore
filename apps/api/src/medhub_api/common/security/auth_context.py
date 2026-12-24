from dataclasses import dataclass
from uuid import UUID

from medhub_api.common.enums.account_scope import AccountScope
from medhub_api.common.enums.clinic_role import ClinicRole
from medhub_api.common.enums.locale import Locale
from medhub_api.common.security.permissions import Permission


@dataclass(frozen=True, slots=True)
class AuthContext:
    """抽象認證上下文（對齊 01_02/D-25）：業務層僅依賴此物件，不耦合 Cookie 或 Session 實作細節。"""

    user_id: UUID
    account_scope: AccountScope
    clinic_id: UUID | None
    email: str
    display_name: str
    roles: frozenset[ClinicRole]
    permissions: frozenset[Permission]
    must_change_password: bool
    preferred_locale: Locale | None
    session_id: str
    auth_method: str
    used_rescue_channel: bool
