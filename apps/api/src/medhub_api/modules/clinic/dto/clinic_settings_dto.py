from datetime import datetime
from uuid import UUID

from pydantic import Field

from medhub_api.common.dto.base_dto import BaseDto
from medhub_api.common.enums.clinic_role import ClinicRole
from medhub_api.common.enums.locale import Locale
from medhub_api.modules.clinic.enums.clinic_field_enums import (
    FieldRequiredMode,
    FieldSettingScope,
)
from medhub_api.modules.clinic.enums.outpatient_workflow_mode import OutpatientWorkflowMode


def _empty_clinic_roles() -> list[ClinicRole]:
    return []


class FieldSettingItemDto(BaseDto):
    """單一預置擴充欄位顯示／必填規則回應 DTO。"""

    scope: FieldSettingScope
    field_key: str
    is_visible: bool
    is_required: bool
    required_roles: list[ClinicRole] = Field(default_factory=_empty_clinic_roles)
    required_mode: FieldRequiredMode


class ClinicProfileResponseDto(BaseDto):
    """診所基本資料與診所端 4 欄規則回應 DTO（API #1、#2）。"""

    id: UUID
    name: str
    address: str
    phone: str
    default_locale: Locale
    responsible_doctor_name: str | None
    institution_code: str | None
    specialty: str | None
    practice_license_number: str | None
    field_settings: list[FieldSettingItemDto]
    updated_at: datetime


class UpdateClinicProfileRequestDto(BaseDto):
    """更新診所基本資料請求 DTO（含診所預設語系單一修改出口，對齊 01_03/D-04）。"""

    name: str = Field(min_length=1, max_length=200)
    address: str = Field(min_length=1, max_length=500)
    phone: str = Field(min_length=1, max_length=50)
    default_locale: Locale
    responsible_doctor_name: str | None = Field(default=None, max_length=120)
    institution_code: str | None = Field(default=None, max_length=32)
    specialty: str | None = Field(default=None, max_length=120)
    practice_license_number: str | None = Field(default=None, max_length=100)


class ClinicFieldSettingsResponseDto(BaseDto):
    """後台表單欄位規則完整回應 DTO（API #3、#4；擴充 PATIENT 10 欄與鎖定 3 欄）。"""

    locked_clinic_fields: list[str]
    locked_staff_fields: list[str]
    locked_patient_fields: list[str]
    clinic_fields: list[FieldSettingItemDto]
    staff_fields: list[FieldSettingItemDto]
    patient_fields: list[FieldSettingItemDto]


class UpdateFieldSettingItemDto(BaseDto):
    """整批更新單一預置欄位規則請求項目 DTO。"""

    scope: FieldSettingScope
    field_key: str = Field(min_length=1, max_length=64)
    is_visible: bool
    is_required: bool = False
    required_roles: list[ClinicRole] = Field(default_factory=_empty_clinic_roles)


class UpdateClinicFieldSettingsRequestDto(BaseDto):
    """整批更新預置擴充欄位規則請求 DTO（API #4）。"""

    items: list[UpdateFieldSettingItemDto] = Field(min_length=1)


class ClinicPoliciesResponseDto(BaseDto):
    """高權限政策開關與防鎖死安全指標回應 DTO（API #5、#6；擴充門診與 Vital Signs 政策）。"""

    allow_password_login: bool
    allow_badge_login: bool
    outpatient_workflow_mode: OutpatientWorkflowMode
    allow_doctor_edit_vital_signs: bool
    active_owner_count: int
    active_badged_owner_count: int
    updated_at: datetime


class UpdateClinicPoliciesRequestDto(BaseDto):
    """更新高權限政策開關請求 DTO（API #6；新政策選填以維持向後相容）。"""

    allow_password_login: bool
    allow_badge_login: bool
    outpatient_workflow_mode: OutpatientWorkflowMode | None = None
    allow_doctor_edit_vital_signs: bool | None = None
