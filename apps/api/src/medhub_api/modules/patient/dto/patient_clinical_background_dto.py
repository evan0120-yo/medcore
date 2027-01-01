from datetime import datetime
from uuid import UUID

from pydantic import Field

from medhub_api.common.dto.base_dto import BaseDto
from medhub_api.modules.clinic.dto.clinic_settings_dto import FieldSettingItemDto
from medhub_api.modules.patient.enums.patient_enums import ExternalMedicationSourceType


def _empty_medications() -> list["UpsertExternalMedicationItemDto"]:
    return []


class ExternalMedicationItemDto(BaseDto):
    """單筆他院用藥回應 DTO（支援多家他院分列與軟停用留痕，對齊 02_01/D-02）。"""

    id: UUID
    source_institution_name: str | None
    medication_text: str
    dosage_note: str | None
    source_type: ExternalMedicationSourceType
    is_active: bool
    updated_by_name: str | None
    updated_at: datetime


class UpsertExternalMedicationItemDto(BaseDto):
    """維護單筆他院用藥請求項目 DTO（他院名稱選填、藥名描述必填）。"""

    id: UUID | None = None
    source_institution_name: str | None = Field(default=None, max_length=160)
    medication_text: str = Field(min_length=1, max_length=255)
    dosage_note: str | None = Field(default=None, max_length=255)
    is_active: bool = True


class PatientClinicalBackgroundResponseDto(BaseDto):
    """病人初診健康背景與多筆他院用藥回應 DTO（API #9、#10）。"""

    patient_id: UUID
    past_medical_history: str | None
    surgical_history: str | None
    family_social_history: str | None
    special_notes: str | None
    external_medications: list[ExternalMedicationItemDto]
    updated_by_name: str | None
    updated_at: datetime | None
    field_settings: list[FieldSettingItemDto]


class UpdatePatientClinicalBackgroundRequestDto(BaseDto):
    """更新初診健康背景與維護多筆他院用藥請求 DTO（API #10）。"""

    past_medical_history: str | None = None
    surgical_history: str | None = None
    family_social_history: str | None = None
    special_notes: str | None = None
    external_medications: list[UpsertExternalMedicationItemDto] = Field(
        default_factory=_empty_medications
    )
