from datetime import datetime
from uuid import UUID

from pydantic import Field

from medhub_api.common.dto.base_dto import BaseDto
from medhub_api.common.enums.clinic_role import ClinicRole
from medhub_api.common.security.permissions import (
    Permission,
    PermissionGroup,
    PermissionOverrideEffect,
)


class PermissionCatalogItemDto(BaseDto):
    """單一權限目錄回應項目（對齊 01_03/D-08）。"""

    code: Permission
    group: PermissionGroup
    implemented_in: str
    is_owner_restricted: bool
    is_statutory_clinical: bool
    default_roles: list[ClinicRole]


class PermissionCatalogResponseDto(BaseDto):
    """Hybrid RBAC 權限目錄與 6 角色預設映射回應 DTO（API #7）。"""

    permissions: list[PermissionCatalogItemDto]
    role_defaults: dict[ClinicRole, list[Permission]]


class PermissionOverrideDto(BaseDto):
    """單筆個人權限差異覆寫項目 DTO（GRANT / DENY）。"""

    permission: Permission
    effect: PermissionOverrideEffect


class StaffListItemDto(BaseDto):
    """員工清單單筆回應 DTO（含 E2 唯讀保護旗標 canManage，對齊 API #8）。"""

    id: UUID
    email: str
    display_name: str
    roles: list[ClinicRole]
    is_active: bool
    is_clinic_owner: bool
    can_manage: bool
    has_password_set: bool
    must_change_password: bool
    has_bound_badge: bool
    badge_display_hint: str | None
    override_count: int
    job_title: str | None
    employee_code: str | None
    phone: str | None
    created_at: datetime


class StaffListResponseDto(BaseDto):
    """員工清單分頁回應 DTO（API #8）。"""

    items: list[StaffListItemDto]
    total: int
    page: int
    page_size: int


class StaffDetailResponseDto(BaseDto):
    """單一員工完整詳情回應 DTO（含 6 預置擴充欄與 Hybrid RBAC 覆寫，對齊 API #9）。"""

    id: UUID
    email: str
    display_name: str
    roles: list[ClinicRole]
    role_default_permissions: list[Permission]
    permission_overrides: list[PermissionOverrideDto]
    effective_permissions: list[Permission]
    medical_license_number: str | None
    controlled_drug_license_number: str | None
    job_title: str | None
    employee_code: str | None
    phone: str | None
    notes: str | None
    has_password_set: bool
    must_change_password: bool
    has_bound_badge: bool
    badge_display_hint: str | None
    is_active: bool
    is_clinic_owner: bool
    can_manage: bool
    can_edit_permissions: bool
    created_at: datetime
    updated_at: datetime


def _empty_permission_overrides() -> list[PermissionOverrideDto]:
    return []


class CreateStaffRequestDto(BaseDto):
    """建立員工帳號請求 DTO（含選配現場綁卡與 Hybrid RBAC 覆寫，對齊 API #10）。"""

    display_name: str = Field(min_length=1, max_length=120)
    email: str = Field(min_length=3, max_length=255)
    roles: list[ClinicRole] = Field(min_length=1)
    medical_license_number: str | None = Field(default=None, max_length=100)
    controlled_drug_license_number: str | None = Field(default=None, max_length=100)
    job_title: str | None = Field(default=None, max_length=100)
    employee_code: str | None = Field(default=None, max_length=64)
    phone: str | None = Field(default=None, max_length=50)
    notes: str | None = Field(default=None, max_length=2000)
    badge_code: str | None = Field(default=None, max_length=128)
    permission_overrides: list[PermissionOverrideDto] = Field(
        default_factory=_empty_permission_overrides
    )


class CreateStaffResponseDto(BaseDto):
    """建立員工帳號回應 DTO（僅本次回傳一次性臨時密碼，對齊 API #10）。"""

    staff: StaffDetailResponseDto
    temporary_password: str | None


class UpdateStaffRequestDto(BaseDto):
    """編輯員工資料、角色與個人權限覆寫請求 DTO（對齊 API #11）。"""

    display_name: str = Field(min_length=1, max_length=120)
    email: str = Field(min_length=3, max_length=255)
    roles: list[ClinicRole] = Field(min_length=1)
    medical_license_number: str | None = Field(default=None, max_length=100)
    controlled_drug_license_number: str | None = Field(default=None, max_length=100)
    job_title: str | None = Field(default=None, max_length=100)
    employee_code: str | None = Field(default=None, max_length=64)
    phone: str | None = Field(default=None, max_length=50)
    notes: str | None = Field(default=None, max_length=2000)
    permission_overrides: list[PermissionOverrideDto] | None = None


class ResetStaffPasswordResponseDto(BaseDto):
    """重設員工一次性臨時密碼回應 DTO（API #14）。"""

    user_id: UUID
    temporary_password: str
    revoked_session_count: int


class BindStaffBadgeRequestDto(BaseDto):
    """綁定或換綁員工卡請求 DTO（API #15）。"""

    badge_code: str = Field(min_length=1, max_length=128)
