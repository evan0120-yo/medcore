from collections.abc import Sequence
from dataclasses import dataclass
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from medhub_api.common.enums.error_code import ErrorCode
from medhub_api.common.exceptions.business_exception import BusinessException
from medhub_api.common.security.auth_context import AuthContext
from medhub_api.modules.clinic.dto.clinic_settings_dto import FieldSettingItemDto
from medhub_api.modules.clinic.enums.clinic_field_enums import (
    PATIENT_CLINICAL_BACKGROUND_FIELD_KEYS,
    PatientFieldKey,
)
from medhub_api.modules.patient.dto.patient_clinical_background_dto import (
    PatientClinicalBackgroundResponseDto,
    UpdatePatientClinicalBackgroundRequestDto,
)
from medhub_api.modules.patient.enums.patient_enums import ExternalMedicationSourceType
from medhub_api.modules.patient.repositories.patient_clinical_background_repository import (
    PatientClinicalBackgroundRepository,
)
from medhub_api.modules.patient.repositories.patient_repository import PatientRepository
from medhub_api.modules.patient.services.queries.patient_query_service import (
    to_clinical_background_dto,
)


def _clean_text(raw: str | None, *, max_length: int | None = None) -> str | None:
    if raw is None:
        return None
    trimmed = raw.strip()
    if not trimmed:
        return None
    if max_length is not None and len(trimmed) > max_length:
        raise BusinessException(
            code=ErrorCode.VALIDATION_ERROR,
            message_key="errors.common.validationFailed",
            status_code=400,
        )
    return trimmed


@dataclass(frozen=True, slots=True)
class NormalizedExternalMedicationInput:
    """經正規化後之單筆他院用藥輸入。"""

    id: UUID | None
    source_institution_name: str | None
    medication_text: str
    dosage_note: str | None
    is_active: bool


@dataclass(frozen=True, slots=True)
class NormalizedClinicalBackgroundInput:
    """經正規化與動態必填驗證後之初診健康背景輸入。"""

    past_medical_history: str | None
    surgical_history: str | None
    family_social_history: str | None
    special_notes: str | None
    external_medications: tuple[NormalizedExternalMedicationInput, ...]


class PatientClinicalBackgroundCommandService:
    """初診健康背景與多家他院用藥寫入服務（僅供本模組 CommandUseCase 呼叫，對齊 02_01/D-02）。"""

    def __init__(
        self,
        patient_repository: PatientRepository,
        clinical_background_repository: PatientClinicalBackgroundRepository,
    ) -> None:
        self._patient_repository = patient_repository
        self._clinical_background_repository = clinical_background_repository

    def normalize_and_validate(
        self,
        payload: UpdatePatientClinicalBackgroundRequestDto,
        patient_field_rules: Sequence[FieldSettingItemDto],
    ) -> NormalizedClinicalBackgroundInput:
        """正規化 4 文本欄與多筆他院用藥，並依現行健康背景 5 欄顯示／必填規則驗證。"""
        past_medical_history = _clean_text(payload.past_medical_history)
        surgical_history = _clean_text(payload.surgical_history)
        family_social_history = _clean_text(payload.family_social_history)
        special_notes = _clean_text(payload.special_notes)

        normalized_meds: list[NormalizedExternalMedicationInput] = []
        for med in payload.external_medications:
            med_text = _clean_text(med.medication_text, max_length=255)
            if med_text is None:
                raise BusinessException(
                    code=ErrorCode.VALIDATION_ERROR,
                    message_key="errors.common.validationFailed",
                    status_code=400,
                )
            normalized_meds.append(
                NormalizedExternalMedicationInput(
                    id=med.id,
                    source_institution_name=_clean_text(
                        med.source_institution_name, max_length=160
                    ),
                    medication_text=med_text,
                    dosage_note=_clean_text(med.dosage_note, max_length=255),
                    is_active=med.is_active,
                )
            )

        has_active_med = any(item.is_active for item in normalized_meds)
        missing_fields: list[str] = []
        for rule in patient_field_rules:
            if rule.field_key not in PATIENT_CLINICAL_BACKGROUND_FIELD_KEYS:
                continue
            if not rule.is_visible or not rule.is_required:
                continue

            if (
                (
                    rule.field_key == PatientFieldKey.PAST_MEDICAL_HISTORY.value
                    and past_medical_history is None
                )
                or (
                    rule.field_key == PatientFieldKey.SURGICAL_HISTORY.value
                    and surgical_history is None
                )
                or (
                    rule.field_key == PatientFieldKey.CURRENT_MEDICATIONS.value
                    and not has_active_med
                )
                or (
                    rule.field_key == PatientFieldKey.FAMILY_SOCIAL_HISTORY.value
                    and family_social_history is None
                )
                or (rule.field_key == PatientFieldKey.SPECIAL_NOTES.value and special_notes is None)
            ):
                missing_fields.append(rule.field_key)

        if missing_fields:
            raise BusinessException(
                code=ErrorCode.REQUIRED_FIELD_MISSING,
                message_key="errors.clinic.requiredFieldMissing",
                status_code=400,
                details={"missingFields": missing_fields},
            )

        return NormalizedClinicalBackgroundInput(
            past_medical_history=past_medical_history,
            surgical_history=surgical_history,
            family_social_history=family_social_history,
            special_notes=special_notes,
            external_medications=tuple(normalized_meds),
        )

    async def upsert_clinical_background(
        self,
        session: AsyncSession,
        *,
        clinic_id: UUID,
        patient_id: UUID,
        normalized: NormalizedClinicalBackgroundInput,
        auth_context: AuthContext,
        clinical_field_settings: list[FieldSettingItemDto],
    ) -> tuple[PatientClinicalBackgroundResponseDto, dict[str, object], dict[str, object], str]:
        """更新 1:1 初診健康背景並同步 1:N 他院用藥子表（未列舊項軟停用，回傳隱私安全稽核摘要）。"""
        patient = await self._patient_repository.get_by_id(
            session, clinic_id=clinic_id, patient_id=patient_id
        )
        if patient is None:
            raise BusinessException(
                code=ErrorCode.RESOURCE_NOT_FOUND,
                message_key="errors.common.notFound",
                status_code=404,
            )

        existing_bg = await self._clinical_background_repository.get_background_by_patient_id(
            session, clinic_id=clinic_id, patient_id=patient_id
        )
        existing_meds = await self._clinical_background_repository.list_external_medications(
            session, clinic_id=clinic_id, patient_id=patient_id
        )
        existing_med_map = {item.id: item for item in existing_meds}

        # 僅記錄隱私安全摘要計數供全域 audit_logs 使用，嚴禁外洩病史與用藥明文（對齊 02_01/D-06）
        safe_before: dict[str, object] = {
            "chartNo": patient.chart_no,
            "filledTextFieldCount": sum(
                1
                for val in (
                    existing_bg.past_medical_history if existing_bg else None,
                    existing_bg.surgical_history if existing_bg else None,
                    existing_bg.family_social_history if existing_bg else None,
                    existing_bg.special_notes if existing_bg else None,
                )
                if val
            ),
            "activeExternalMedicationCount": sum(1 for item in existing_meds if item.is_active),
        }

        updated_bg = await self._clinical_background_repository.upsert_background(
            session,
            clinic_id=clinic_id,
            patient_id=patient_id,
            past_medical_history=normalized.past_medical_history,
            surgical_history=normalized.surgical_history,
            family_social_history=normalized.family_social_history,
            special_notes=normalized.special_notes,
            updated_by_id=auth_context.user_id,
            updated_by_name=auth_context.display_name,
        )

        kept_ids: set[UUID] = set()
        for med_input in normalized.external_medications:
            if med_input.id is not None and med_input.id in existing_med_map:
                existing_med = existing_med_map[med_input.id]
                await self._clinical_background_repository.update_external_medication(
                    session,
                    medication=existing_med,
                    source_institution_name=med_input.source_institution_name,
                    medication_text=med_input.medication_text,
                    dosage_note=med_input.dosage_note,
                    is_active=med_input.is_active,
                    updated_by_id=auth_context.user_id,
                    updated_by_name=auth_context.display_name,
                )
                kept_ids.add(existing_med.id)
            else:
                created_med = await self._clinical_background_repository.create_external_medication(
                    session,
                    clinic_id=clinic_id,
                    patient_id=patient_id,
                    source_institution_name=med_input.source_institution_name,
                    medication_text=med_input.medication_text,
                    dosage_note=med_input.dosage_note,
                    source_type=ExternalMedicationSourceType.PATIENT_REPORTED.value,
                    is_active=med_input.is_active,
                    updated_by_id=auth_context.user_id,
                    updated_by_name=auth_context.display_name,
                )
                kept_ids.add(created_med.id)

        # 未列於本次清單中之原有效項目改採軟停用（is_active=False）留痕，不物理刪除
        for existing_med in existing_meds:
            if existing_med.is_active and existing_med.id not in kept_ids:
                await self._clinical_background_repository.deactivate_external_medication(
                    session,
                    medication=existing_med,
                    updated_by_id=auth_context.user_id,
                    updated_by_name=auth_context.display_name,
                )

        latest_meds = await self._clinical_background_repository.list_external_medications(
            session, clinic_id=clinic_id, patient_id=patient_id
        )
        safe_after: dict[str, object] = {
            "chartNo": patient.chart_no,
            "filledTextFieldCount": sum(
                1
                for val in (
                    updated_bg.past_medical_history,
                    updated_bg.surgical_history,
                    updated_bg.family_social_history,
                    updated_bg.special_notes,
                )
                if val
            ),
            "activeExternalMedicationCount": sum(1 for item in latest_meds if item.is_active),
        }

        dto = to_clinical_background_dto(
            patient_id=patient.id,
            background=updated_bg,
            medications=latest_meds,
            field_settings=clinical_field_settings,
        )
        return dto, safe_before, safe_after, patient.chart_no
