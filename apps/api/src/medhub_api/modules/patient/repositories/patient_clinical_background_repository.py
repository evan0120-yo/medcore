from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from medhub_api.modules.patient.models.patient_clinical_background_model import (
    PatientClinicalBackgroundModel,
)
from medhub_api.modules.patient.models.patient_external_medication_model import (
    PatientExternalMedicationModel,
)


class PatientClinicalBackgroundRepository:
    """patient_clinical_backgrounds 與 patient_external_medications 純存取層（不含業務邏輯、不自行 commit）。"""

    async def get_background_by_patient_id(
        self,
        session: AsyncSession,
        *,
        clinic_id: UUID,
        patient_id: UUID,
    ) -> PatientClinicalBackgroundModel | None:
        stmt = select(PatientClinicalBackgroundModel).where(
            PatientClinicalBackgroundModel.clinic_id == clinic_id,
            PatientClinicalBackgroundModel.patient_id == patient_id,
        )
        result = await session.execute(stmt)
        return result.scalar_one_or_none()

    async def upsert_background(
        self,
        session: AsyncSession,
        *,
        clinic_id: UUID,
        patient_id: UUID,
        past_medical_history: str | None,
        surgical_history: str | None,
        family_social_history: str | None,
        special_notes: str | None,
        updated_by_id: UUID,
        updated_by_name: str,
    ) -> PatientClinicalBackgroundModel:
        existing = await self.get_background_by_patient_id(
            session, clinic_id=clinic_id, patient_id=patient_id
        )
        now = datetime.now(UTC)
        if existing is not None:
            existing.past_medical_history = past_medical_history
            existing.surgical_history = surgical_history
            existing.family_social_history = family_social_history
            existing.special_notes = special_notes
            existing.updated_by_id = updated_by_id
            existing.updated_by_name = updated_by_name
            existing.updated_at = now
            await session.flush()
            return existing

        model = PatientClinicalBackgroundModel(
            patient_id=patient_id,
            clinic_id=clinic_id,
            past_medical_history=past_medical_history,
            surgical_history=surgical_history,
            family_social_history=family_social_history,
            special_notes=special_notes,
            updated_by_id=updated_by_id,
            updated_by_name=updated_by_name,
        )
        session.add(model)
        await session.flush()
        return model

    async def list_external_medications(
        self,
        session: AsyncSession,
        *,
        clinic_id: UUID,
        patient_id: UUID,
    ) -> list[PatientExternalMedicationModel]:
        stmt = (
            select(PatientExternalMedicationModel)
            .where(
                PatientExternalMedicationModel.clinic_id == clinic_id,
                PatientExternalMedicationModel.patient_id == patient_id,
            )
            .order_by(
                PatientExternalMedicationModel.is_active.desc(),
                PatientExternalMedicationModel.created_at.asc(),
            )
        )
        result = await session.execute(stmt)
        return list(result.scalars().all())

    async def create_external_medication(
        self,
        session: AsyncSession,
        *,
        clinic_id: UUID,
        patient_id: UUID,
        source_institution_name: str | None,
        medication_text: str,
        dosage_note: str | None,
        source_type: str,
        is_active: bool,
        updated_by_id: UUID,
        updated_by_name: str,
    ) -> PatientExternalMedicationModel:
        model = PatientExternalMedicationModel(
            clinic_id=clinic_id,
            patient_id=patient_id,
            source_institution_name=source_institution_name,
            medication_text=medication_text,
            dosage_note=dosage_note,
            source_type=source_type,
            source_clinic_id=None,
            is_active=is_active,
            updated_by_id=updated_by_id,
            updated_by_name=updated_by_name,
        )
        session.add(model)
        await session.flush()
        return model

    async def update_external_medication(
        self,
        session: AsyncSession,
        *,
        medication: PatientExternalMedicationModel,
        source_institution_name: str | None,
        medication_text: str,
        dosage_note: str | None,
        is_active: bool,
        updated_by_id: UUID,
        updated_by_name: str,
    ) -> PatientExternalMedicationModel:
        medication.source_institution_name = source_institution_name
        medication.medication_text = medication_text
        medication.dosage_note = dosage_note
        medication.is_active = is_active
        medication.updated_by_id = updated_by_id
        medication.updated_by_name = updated_by_name
        medication.updated_at = datetime.now(UTC)
        await session.flush()
        return medication

    async def deactivate_external_medication(
        self,
        session: AsyncSession,
        *,
        medication: PatientExternalMedicationModel,
        updated_by_id: UUID,
        updated_by_name: str,
    ) -> PatientExternalMedicationModel:
        """軟停用既有用藥紀錄留痕（不物理刪除）。"""
        medication.is_active = False
        medication.updated_by_id = updated_by_id
        medication.updated_by_name = updated_by_name
        medication.updated_at = datetime.now(UTC)
        await session.flush()
        return medication
