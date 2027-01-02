from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from medhub_api.common.enums.account_scope import AccountScope
from medhub_api.common.enums.clinic_role import ClinicRole
from medhub_api.common.enums.locale import Locale
from medhub_api.common.security.permissions import Permission, PermissionOverrideEffect


@dataclass(frozen=True, slots=True)
class BadgeSummaryDto:
    """員工卡綁定摘要（絕不含原始卡號明文，對齊 01_02/D-05）。"""

    has_bound_badge: bool
    badge_display_hint: str | None


@dataclass(frozen=True, slots=True)
class StaffAuthSnapshotDto:
    """認證／守門即時核對之帳號最新快照（對齊 01_02/D-12 方案 A、01_03/D-07 個人權限覆寫）。"""

    id: UUID
    account_scope: AccountScope
    clinic_id: UUID | None
    email: str
    display_name: str
    password_hash: str | None
    must_change_password: bool
    password_rescue_expires_at: datetime | None
    preferred_locale: Locale | None
    is_active: bool
    roles: frozenset[ClinicRole]
    created_at: datetime
    permission_overrides: tuple[tuple[Permission, PermissionOverrideEffect], ...] = ()
    medical_license_number: str | None = None
    controlled_drug_license_number: str | None = None
    job_title: str | None = None
    employee_code: str | None = None
    phone: str | None = None
    notes: str | None = None


@dataclass(frozen=True, slots=True)
class BadgeVerificationResultDto:
    """純員工卡反查驗證結果（獨立於 Session，供登入與未來 04/05 二次刷卡 Filter 共用，對齊 D-21）。"""

    user: StaffAuthSnapshotDto
    display_hint: str


@dataclass(frozen=True, slots=True)
class ClinicOwnerSummaryDto:
    """平台查詢用之診所負責人摘要 DTO（嚴格收斂於 CLINIC_OWNER，對齊 D-29）。"""

    id: UUID
    email: str
    display_name: str
    is_active: bool
    must_change_password: bool
    has_bound_badge: bool
    badge_display_hint: str | None
    password_rescue_expires_at: datetime | None
    created_at: datetime


@dataclass(frozen=True, slots=True)
class CreateClinicOwnerCommand:
    """建立診所負責人帳號命令。"""

    clinic_id: UUID
    email: str
    display_name: str
    password_hash: str


@dataclass(frozen=True, slots=True)
class ResetOwnerPasswordForRescueCommand:
    """E6 平台緊急救援重設負責人臨時密碼命令。"""

    clinic_id: UUID
    user_id: UUID
    password_hash: str
    rescue_expires_at: datetime


@dataclass(frozen=True, slots=True)
class UpdateUserPasswordCommand:
    """更新個人密碼並解除強制改密標記命令。"""

    user_id: UUID
    password_hash: str


@dataclass(frozen=True, slots=True)
class UpdateUserLocaleCommand:
    """更新個人語系偏好命令。"""

    user_id: UUID
    preferred_locale: Locale


@dataclass(frozen=True, slots=True)
class SchedulablePractitionerDto:
    """可擔任開診主診人員之員工摘要（由 ENCOUNTER_WRITE 能力驅動，對齊 HL7 FHIR Practitioner 與 02_02/D-04）。"""

    id: UUID
    display_name: str
    primary_role: ClinicRole
    roles: tuple[ClinicRole, ...]
    job_title: str | None


@dataclass(frozen=True, slots=True)
class StaffPractitionerStatusDto:
    """主診人員現行狀態摘要（供週表範本顯示名稱與失格／停用警示，對齊 02_02/D-04、D-10）。"""

    id: UUID
    display_name: str
    is_active: bool
    is_eligible: bool
    primary_role: ClinicRole
    roles: tuple[ClinicRole, ...]
    job_title: str | None
