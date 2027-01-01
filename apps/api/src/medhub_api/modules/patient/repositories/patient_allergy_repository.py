from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from medhub_api.modules.patient.enums.patient_enums import AllergyItemStatus
from medhub_api.modules.patient.models.patient_allergy_log_model import PatientAllergyLogModel
from medhub_api.modules.patient.models.patient_allergy_model import PatientAllergyModel


class PatientAllergyRepository:
    """patient_allergies 與 patient_allergy_logs 純存取層（僅允許軟解除 REMOVED，嚴禁物理 DELETE）。"""

    async def list_items_by_patient(
        self,
        session: AsyncSession,
        *,
        clinic_id: UUID,
        patient_id: UUID,
    ) -> list[PatientAllergyModel]:
        stmt = (
            select(PatientAllergyModel)
            .where(
                PatientAllergyModel.clinic_id == clinic_id,
                PatientAllergyModel.patient_id == patient_id,
            )
            .order_by(PatientAllergyModel.created_at.asc())
        )
        result = await session.execute(stmt)
        return list(result.scalars().all())

    async def create_item(
        self,
        session: AsyncSession,
        *,
        clinic_id: UUID,
        patient_id: UUID,
        substance: str,
        category: str,
        reaction: str | None,
        severity: str,
        note: str | None,
        created_by_id: UUID,
        created_by_name: str,
    ) -> PatientAllergyModel:
        model = PatientAllergyModel(
            clinic_id=clinic_id,
            patient_id=patient_id,
            substance=substance,
            category=category,
            reaction=reaction,
            severity=severity,
            note=note,
            status=AllergyItemStatus.ACTIVE.value,
            created_by_id=created_by_id,
            created_by_name=created_by_name,
        )
        session.add(model)
        await session.flush()
        return model

    async def update_active_item(
        self,
        session: AsyncSession,
        *,
        item: PatientAllergyModel,
        substance: str,
        category: str,
        reaction: str | None,
        severity: str,
        note: str | None,
    ) -> PatientAllergyModel:
        item.substance = substance
        item.category = category
        item.reaction = reaction
        item.severity = severity
        item.note = note
        item.updated_at = datetime.now(UTC)
        await session.flush()
        return item

    async def mark_item_removed(
        self,
        session: AsyncSession,
        *,
        item: PatientAllergyModel,
        removed_by_id: UUID,
        removed_by_name: str,
        removal_reason: str | None,
    ) -> PatientAllergyModel:
        """軟解除過敏項目並留存操作者、時間與解除原因（嚴禁物理刪除）。"""
        now = datetime.now(UTC)
        item.status = AllergyItemStatus.REMOVED.value
        item.removed_by_id = removed_by_id
        item.removed_by_name = removed_by_name
        item.removed_at = now
        item.removal_reason = removal_reason
        item.updated_at = now
        await session.flush()
        return item

    async def list_logs_by_patient(
        self,
        session: AsyncSession,
        *,
        clinic_id: UUID,
        patient_id: UUID,
    ) -> list[PatientAllergyLogModel]:
        stmt = (
            select(PatientAllergyLogModel)
            .where(
                PatientAllergyLogModel.clinic_id == clinic_id,
                PatientAllergyLogModel.patient_id == patient_id,
            )
            .order_by(PatientAllergyLogModel.created_at.desc())
        )
        result = await session.execute(stmt)
        return list(result.scalars().all())

    async def create_log(
        self,
        session: AsyncSession,
        *,
        clinic_id: UUID,
        patient_id: UUID,
        actor_user_id: UUID,
        actor_display_name: str,
        action_type: str,
        before_snapshot: dict[str, object],
        after_snapshot: dict[str, object],
    ) -> PatientAllergyLogModel:
        log = PatientAllergyLogModel(
            clinic_id=clinic_id,
            patient_id=patient_id,
            actor_user_id=actor_user_id,
            actor_display_name=actor_display_name,
            action_type=action_type,
            before_snapshot=before_snapshot,
            after_snapshot=after_snapshot,
        )
        session.add(log)
        await session.flush()
        return log
