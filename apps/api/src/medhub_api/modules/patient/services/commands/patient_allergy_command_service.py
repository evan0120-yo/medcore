from collections.abc import Iterable
from dataclasses import dataclass
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from medhub_api.common.enums.error_code import ErrorCode
from medhub_api.common.exceptions.business_exception import BusinessException
from medhub_api.common.security.auth_context import AuthContext
from medhub_api.modules.patient.dto.patient_allergy_dto import (
    PatientAllergyDetailResponseDto,
    UpdatePatientAllergiesRequestDto,
)
from medhub_api.modules.patient.enums.patient_enums import (
    AllergyCategory,
    AllergyItemStatus,
    AllergyLogActionType,
    AllergySeverity,
    AllergyStatus,
)
from medhub_api.modules.patient.models.patient_allergy_model import PatientAllergyModel
from medhub_api.modules.patient.models.patient_model import PatientModel
from medhub_api.modules.patient.repositories.patient_allergy_repository import (
    PatientAllergyRepository,
)
from medhub_api.modules.patient.repositories.patient_repository import PatientRepository
from medhub_api.modules.patient.services.queries.patient_query_service import to_allergy_detail_dto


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
class NormalizedAllergyItemInput:
    """經正規化之單筆有效過敏原輸入。"""

    id: UUID | None
    substance: str
    category: AllergyCategory
    reaction: str | None
    severity: AllergySeverity
    note: str | None


@dataclass(frozen=True, slots=True)
class NormalizedAllergyUpdateInput:
    """經三態一致性驗證後之過敏史寫入結構。"""

    allergy_status: AllergyStatus
    major_clinical_notes: str | None
    items: tuple[NormalizedAllergyItemInput, ...]
    removal_reasons: dict[UUID, str | None]


def _build_clinical_snapshot(
    patient: PatientModel,
    items: Iterable[PatientAllergyModel],
) -> dict[str, object]:
    """建構存於專屬 patient_allergy_logs 之完整前後快照（僅臨床權限可讀）。"""
    active_list: list[dict[str, object]] = []
    removed_list: list[dict[str, object]] = []
    for item in items:
        row: dict[str, object] = {
            "id": str(item.id),
            "substance": item.substance,
            "category": item.category,
            "reaction": item.reaction,
            "severity": item.severity,
            "note": item.note,
            "status": item.status,
        }
        if item.status == AllergyItemStatus.ACTIVE.value:
            active_list.append(row)
        else:
            row["removedByName"] = item.removed_by_name
            row["removedAt"] = item.removed_at.isoformat() if item.removed_at else None
            row["removalReason"] = item.removal_reason
            removed_list.append(row)

    return {
        "allergyStatus": patient.allergy_status,
        "majorClinicalNotes": patient.major_clinical_notes,
        "activeItems": active_list,
        "removedItems": removed_list,
    }


def _build_privacy_safe_audit_summary(
    patient: PatientModel,
    items: Iterable[PatientAllergyModel],
) -> dict[str, object]:
    """建構全域 audit_logs 用之隱私安全摘要（嚴禁包含任何過敏原名稱或懷孕明文，對齊 02_01/D-06）。"""
    items_list = list(items)
    return {
        "chartNo": patient.chart_no,
        "allergyStatus": patient.allergy_status,
        "hasMajorClinicalNotes": bool(
            patient.major_clinical_notes and patient.major_clinical_notes.strip()
        ),
        "activeItemCount": sum(
            1 for item in items_list if item.status == AllergyItemStatus.ACTIVE.value
        ),
        "removedItemCount": sum(
            1 for item in items_list if item.status == AllergyItemStatus.REMOVED.value
        ),
    }


class PatientAllergyCommandService:
    """過敏史三態、軟解除 REMOVED 與臨床專屬留痕寫入服務（僅供本模組 CommandUseCase 呼叫，對齊 02_01/D-06）。"""

    def __init__(
        self,
        patient_repository: PatientRepository,
        allergy_repository: PatientAllergyRepository,
    ) -> None:
        self._patient_repository = patient_repository
        self._allergy_repository = allergy_repository

    def validate_and_normalize(
        self,
        payload: UpdatePatientAllergiesRequestDto,
    ) -> NormalizedAllergyUpdateInput:
        """驗證過敏史三態與項目一致性，並清理各欄位字串。"""
        major_clinical_notes = _clean_text(payload.major_clinical_notes)
        normalized_items: list[NormalizedAllergyItemInput] = []
        for raw_item in payload.items:
            substance = _clean_text(raw_item.substance, max_length=200)
            if substance is None:
                raise BusinessException(
                    code=ErrorCode.VALIDATION_ERROR,
                    message_key="errors.common.validationFailed",
                    status_code=400,
                )
            normalized_items.append(
                NormalizedAllergyItemInput(
                    id=raw_item.id,
                    substance=substance,
                    category=raw_item.category,
                    reaction=_clean_text(raw_item.reaction, max_length=300),
                    severity=raw_item.severity,
                    note=_clean_text(raw_item.note),
                )
            )

        # 三態一致性守門（對齊 02_01/D-06）
        if payload.allergy_status == AllergyStatus.HAS_ALLERGY and len(normalized_items) == 0:
            raise BusinessException(
                code=ErrorCode.ALLERGY_ITEMS_REQUIRED,
                message_key="errors.patient.allergyItemsRequired",
                status_code=400,
            )
        if (
            payload.allergy_status in (AllergyStatus.NKDA, AllergyStatus.NOT_ASSESSED)
            and len(normalized_items) > 0
        ):
            raise BusinessException(
                code=ErrorCode.ALLERGY_STATUS_CONFLICT,
                message_key="errors.patient.allergyStatusConflict",
                status_code=400,
            )

        removal_reasons: dict[UUID, str | None] = {
            removal.item_id: _clean_text(removal.reason, max_length=300)
            for removal in payload.removals
        }
        return NormalizedAllergyUpdateInput(
            allergy_status=payload.allergy_status,
            major_clinical_notes=major_clinical_notes,
            items=tuple(normalized_items),
            removal_reasons=removal_reasons,
        )

    async def update_allergies(
        self,
        session: AsyncSession,
        *,
        clinic_id: UUID,
        patient_id: UUID,
        normalized: NormalizedAllergyUpdateInput,
        auth_context: AuthContext,
    ) -> tuple[PatientAllergyDetailResponseDto, dict[str, object], dict[str, object], str]:
        """更新過敏史三態與重大註記、軟解除移除項目並寫入專屬留痕表（回傳隱私安全稽核摘要）。"""
        patient = await self._patient_repository.get_by_id(
            session, clinic_id=clinic_id, patient_id=patient_id
        )
        if patient is None:
            raise BusinessException(
                code=ErrorCode.RESOURCE_NOT_FOUND,
                message_key="errors.common.notFound",
                status_code=404,
            )

        existing_items = await self._allergy_repository.list_items_by_patient(
            session, clinic_id=clinic_id, patient_id=patient_id
        )
        previous_status = patient.allergy_status
        before_snapshot = _build_clinical_snapshot(patient, existing_items)
        safe_before = _build_privacy_safe_audit_summary(patient, existing_items)

        existing_active_map = {
            item.id: item
            for item in existing_items
            if item.status == AllergyItemStatus.ACTIVE.value
        }

        # 更新主檔過敏三態與重大臨床註記
        await self._patient_repository.update_allergy_header(
            session,
            patient=patient,
            allergy_status=normalized.allergy_status.value,
            major_clinical_notes=normalized.major_clinical_notes,
            updated_by_id=auth_context.user_id,
            updated_by_name=auth_context.display_name,
        )

        # 增改有效過敏項目
        kept_active_ids: set[UUID] = set()
        for item_input in normalized.items:
            if item_input.id is not None and item_input.id in existing_active_map:
                existing_item = existing_active_map[item_input.id]
                await self._allergy_repository.update_active_item(
                    session,
                    item=existing_item,
                    substance=item_input.substance,
                    category=item_input.category.value,
                    reaction=item_input.reaction,
                    severity=item_input.severity.value,
                    note=item_input.note,
                )
                kept_active_ids.add(existing_item.id)
            else:
                created = await self._allergy_repository.create_item(
                    session,
                    clinic_id=clinic_id,
                    patient_id=patient_id,
                    substance=item_input.substance,
                    category=item_input.category.value,
                    reaction=item_input.reaction,
                    severity=item_input.severity.value,
                    note=item_input.note,
                    created_by_id=auth_context.user_id,
                    created_by_name=auth_context.display_name,
                )
                kept_active_ids.add(created.id)

        # 凡原先有效但未出現在本次有效清單中者，全數軟標 REMOVED 留痕（嚴禁物理 DELETE）
        removed_count = 0
        for active_id, active_item in existing_active_map.items():
            if active_id not in kept_active_ids:
                await self._allergy_repository.mark_item_removed(
                    session,
                    item=active_item,
                    removed_by_id=auth_context.user_id,
                    removed_by_name=auth_context.display_name,
                    removal_reason=normalized.removal_reasons.get(active_id),
                )
                removed_count += 1

        latest_items = await self._allergy_repository.list_items_by_patient(
            session, clinic_id=clinic_id, patient_id=patient_id
        )
        after_snapshot = _build_clinical_snapshot(patient, latest_items)
        safe_after = _build_privacy_safe_audit_summary(patient, latest_items)

        if removed_count > 0:
            action_type = AllergyLogActionType.ALLERGY_ITEM_REMOVED
        elif previous_status != patient.allergy_status:
            action_type = AllergyLogActionType.ALLERGY_STATUS_CHANGED
        else:
            action_type = AllergyLogActionType.ALLERGY_UPDATED

        await self._allergy_repository.create_log(
            session,
            clinic_id=clinic_id,
            patient_id=patient_id,
            actor_user_id=auth_context.user_id,
            actor_display_name=auth_context.display_name,
            action_type=action_type.value,
            before_snapshot=before_snapshot,
            after_snapshot=after_snapshot,
        )

        latest_logs = await self._allergy_repository.list_logs_by_patient(
            session, clinic_id=clinic_id, patient_id=patient_id
        )
        dto = to_allergy_detail_dto(
            patient=patient,
            items=latest_items,
            logs=latest_logs,
            can_edit=True,
        )
        return dto, safe_before, safe_after, patient.chart_no
