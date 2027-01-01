from datetime import datetime
from uuid import UUID

from pydantic import Field

from medhub_api.common.dto.base_dto import BaseDto
from medhub_api.modules.patient.enums.patient_enums import (
    AllergyCategory,
    AllergyItemStatus,
    AllergyLogActionType,
    AllergySeverity,
    AllergyStatus,
)


def _empty_allergy_items() -> list["UpsertPatientAllergyItemDto"]:
    return []


def _empty_removals() -> list["RemovePatientAllergyItemDto"]:
    return []


class PatientAllergyItemDto(BaseDto):
    """單筆過敏項目明細回應 DTO（涵蓋現行有效 ACTIVE 與軟解除歷史 REMOVED，對齊 02_01/D-06）。"""

    id: UUID
    substance: str
    category: AllergyCategory
    reaction: str | None
    severity: AllergySeverity
    note: str | None
    status: AllergyItemStatus
    created_by_name: str
    removed_by_name: str | None
    removed_at: datetime | None
    removal_reason: str | None
    created_at: datetime
    updated_at: datetime


class PatientAllergyLogDto(BaseDto):
    """過敏史與重大臨床註記專屬異動留痕紀錄 DTO（僅臨床權限可查）。"""

    id: UUID
    actor_user_id: UUID
    actor_display_name: str
    action_type: AllergyLogActionType
    before_snapshot: dict[str, object]
    after_snapshot: dict[str, object]
    created_at: datetime


class PatientAllergyDetailResponseDto(BaseDto):
    """點擊防窺 ⚠️ 展開之過敏史、重大註記與異動留痕回應 DTO（API #11、#12）。"""

    patient_id: UUID
    allergy_status: AllergyStatus
    major_clinical_notes: str | None
    has_clinical_alert: bool
    active_items: list[PatientAllergyItemDto]
    removed_items: list[PatientAllergyItemDto]
    logs: list[PatientAllergyLogDto]
    updated_by_name: str | None
    updated_at: datetime | None
    can_edit: bool


class UpsertPatientAllergyItemDto(BaseDto):
    """維護單筆有效過敏項目請求 DTO。"""

    id: UUID | None = None
    substance: str = Field(min_length=1, max_length=200)
    category: AllergyCategory = AllergyCategory.MEDICATION
    reaction: str | None = Field(default=None, max_length=300)
    severity: AllergySeverity = AllergySeverity.UNKNOWN
    note: str | None = None


class RemovePatientAllergyItemDto(BaseDto):
    """軟解除既有效過敏項目之原因明細 DTO（對齊 02_01/D-06）。"""

    item_id: UUID
    reason: str | None = Field(default=None, max_length=300)


class UpdatePatientAllergiesRequestDto(BaseDto):
    """直接維護過敏史三態、過敏項（含軟解除）與重大臨床註記請求 DTO（API #12）。"""

    allergy_status: AllergyStatus
    major_clinical_notes: str | None = None
    items: list[UpsertPatientAllergyItemDto] = Field(default_factory=_empty_allergy_items)
    removals: list[RemovePatientAllergyItemDto] = Field(default_factory=_empty_removals)
