from datetime import date, datetime
from uuid import UUID

from pydantic import Field

from medhub_api.common.dto.base_dto import BaseDto
from medhub_api.modules.clinic.dto.clinic_settings_dto import FieldSettingItemDto
from medhub_api.modules.patient.enums.patient_enums import (
    AllergyStatus,
    PatientGender,
    PatientIdType,
)


class PatientDuplicateCandidateDto(BaseDto):
    """防重複建檔（E1 硬阻擋 / E2 軟警示）原病人摘要 DTO（對齊 02_01/D-05）。"""

    id: UUID
    chart_no: str
    name: str
    birth_date: date
    phone: str | None


class PatientSummaryDto(BaseDto):
    """病人清單與五條件快查單筆摘要 DTO（嚴守防窺：僅回傳 hasClinicalAlert，絕不含過敏或重大註記明文）。"""

    id: UUID
    chart_no: str
    name: str
    gender: PatientGender
    birth_date: date
    phone: str | None
    id_type: PatientIdType
    id_number: str | None
    has_clinical_alert: bool
    allergy_status: AllergyStatus
    updated_at: datetime


class PatientListResponseDto(BaseDto):
    """病人五條件模糊快查與分頁列表回應 DTO（API #5）。"""

    items: list[PatientSummaryDto]
    total: int
    page: int
    page_size: int


class PatientDetailResponseDto(BaseDto):
    """單一病人行政詳情與防窺摘要回應 DTO（API #6、#7、#8；嚴禁曝光過敏與重大註記明文）。"""

    id: UUID
    chart_no: str
    name: str
    gender: PatientGender
    birth_date: date
    phone: str | None
    address: str | None
    id_type: PatientIdType
    id_number: str | None
    emergency_contact_name: str | None
    emergency_contact_relation: str | None
    emergency_contact_phone: str | None
    notes: str | None
    has_clinical_alert: bool
    allergy_status: AllergyStatus
    can_view_allergies: bool
    can_edit_allergies: bool
    can_view_clinical_background: bool
    can_edit_clinical_background: bool
    field_settings: list[FieldSettingItemDto]
    created_at: datetime
    updated_at: datetime


class CreatePatientRequestDto(BaseDto):
    """初診病人建檔請求 DTO（API #7；支援無健保／外籍／新生兒與 E2 二次確認）。"""

    name: str = Field(min_length=1, max_length=200)
    gender: PatientGender
    birth_date: date
    phone: str | None = Field(default=None, max_length=50)
    address: str | None = Field(default=None, max_length=500)
    id_type: PatientIdType = PatientIdType.NONE
    id_number: str | None = Field(default=None, max_length=64)
    emergency_contact_name: str | None = Field(default=None, max_length=120)
    emergency_contact_relation: str | None = Field(default=None, max_length=60)
    emergency_contact_phone: str | None = Field(default=None, max_length=50)
    notes: str | None = None
    confirm_duplicate: bool = False


class UpdatePatientRequestDto(BaseDto):
    """編輯既有病人行政基本資料請求 DTO（API #8；嚴格不含 chartNo 確保病歷號終身唯讀）。"""

    name: str = Field(min_length=1, max_length=200)
    gender: PatientGender
    birth_date: date
    phone: str | None = Field(default=None, max_length=50)
    address: str | None = Field(default=None, max_length=500)
    id_type: PatientIdType = PatientIdType.NONE
    id_number: str | None = Field(default=None, max_length=64)
    emergency_contact_name: str | None = Field(default=None, max_length=120)
    emergency_contact_relation: str | None = Field(default=None, max_length=60)
    emergency_contact_phone: str | None = Field(default=None, max_length=50)
    notes: str | None = None
