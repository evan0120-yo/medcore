from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, datetime, time
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from medhub_api.modules.registration.enums.registration_enums import (
    ACTIVE_REGISTRATION_STATUS_VALUES,
    SUSPEND_ELIGIBLE_STATUS_VALUES,
    UNCONSULTED_REGISTRATION_STATUS_VALUES,
    CoverageType,
    RegistrationStatus,
)
from medhub_api.modules.registration.models.registration_model import RegistrationModel


@dataclass(frozen=True, slots=True)
class SessionRegistrationAggregate:
    """單一診次聚合統計結果（排除 CANCELLED/NO_SHOW 算 active_count，對齊 02_03/D-03、D-08）。"""

    active_count: int = 0
    pending_reschedule_count: int = 0
    in_consultation_count: int = 0
    completed_count: int = 0
    pending_unconsulted_count: int = 0


class RegistrationRepository:
    """registrations 資料表純存取層（不含業務判斷、不自行 commit，嚴禁提供物理刪除方法）。"""

    async def get_by_id(
        self,
        session: AsyncSession,
        *,
        clinic_id: UUID,
        registration_id: UUID,
    ) -> RegistrationModel | None:
        stmt = select(RegistrationModel).where(
            RegistrationModel.clinic_id == clinic_id,
            RegistrationModel.id == registration_id,
        )
        result = await session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_by_id_for_update(
        self,
        session: AsyncSession,
        *,
        clinic_id: UUID,
        registration_id: UUID,
    ) -> RegistrationModel | None:
        stmt = (
            select(RegistrationModel)
            .where(
                RegistrationModel.clinic_id == clinic_id,
                RegistrationModel.id == registration_id,
            )
            .with_for_update()
        )
        result = await session.execute(stmt)
        return result.scalar_one_or_none()

    async def find_active_by_session_and_patient(
        self,
        session: AsyncSession,
        *,
        clinic_id: UUID,
        session_id: UUID,
        patient_id: UUID,
        exclude_registration_id: UUID | None = None,
    ) -> RegistrationModel | None:
        """查詢同病人於目標診次之有效掛號（status NOT IN CANCELLED/NO_SHOW，應用層預檢 E4 TC-036）。"""
        stmt = select(RegistrationModel).where(
            RegistrationModel.clinic_id == clinic_id,
            RegistrationModel.session_id == session_id,
            RegistrationModel.patient_id == patient_id,
            RegistrationModel.status.in_(ACTIVE_REGISTRATION_STATUS_VALUES),
        )
        if exclude_registration_id is not None:
            stmt = stmt.where(RegistrationModel.id != exclude_registration_id)
        result = await session.execute(stmt)
        return result.scalar_one_or_none()

    async def count_active_by_session(
        self,
        session: AsyncSession,
        *,
        clinic_id: UUID,
        session_id: UUID,
    ) -> int:
        """統計目標診次目前有效掛號數（排除 CANCELLED/NO_SHOW，用於名額上限檢查 E5 TC-037）。"""
        stmt = (
            select(func.count())
            .select_from(RegistrationModel)
            .where(
                RegistrationModel.clinic_id == clinic_id,
                RegistrationModel.session_id == session_id,
                RegistrationModel.status.in_(ACTIVE_REGISTRATION_STATUS_VALUES),
            )
        )
        return int((await session.execute(stmt)).scalar_one())

    async def aggregate_counts_by_session_ids(
        self,
        session: AsyncSession,
        *,
        clinic_id: UUID,
        session_ids: Sequence[UUID],
    ) -> dict[UUID, SessionRegistrationAggregate]:
        """單次 GROUP BY 聚合多個診次之各狀態計數（對齊 02_03/D-03、D-08）。"""
        unique_ids = list(set(session_ids))
        if not unique_ids:
            return {}
        stmt = (
            select(
                RegistrationModel.session_id,
                RegistrationModel.status,
                func.count(),
            )
            .where(
                RegistrationModel.clinic_id == clinic_id,
                RegistrationModel.session_id.in_(unique_ids),
            )
            .group_by(RegistrationModel.session_id, RegistrationModel.status)
        )
        rows = (await session.execute(stmt)).all()
        buckets: dict[UUID, dict[str, int]] = {sid: {} for sid in unique_ids}
        for sid, status_val, cnt in rows:
            buckets[sid][str(status_val)] = int(cnt)

        active_set = set(ACTIVE_REGISTRATION_STATUS_VALUES)
        unconsulted_set = set(UNCONSULTED_REGISTRATION_STATUS_VALUES)
        result: dict[UUID, SessionRegistrationAggregate] = {}
        for sid, status_counts in buckets.items():
            result[sid] = SessionRegistrationAggregate(
                active_count=sum(c for st, c in status_counts.items() if st in active_set),
                pending_reschedule_count=status_counts.get(
                    RegistrationStatus.SUSPENDED_PENDING_RESCHEDULE.value, 0
                ),
                in_consultation_count=status_counts.get(
                    RegistrationStatus.IN_CONSULTATION.value, 0
                ),
                completed_count=status_counts.get(RegistrationStatus.COMPLETED.value, 0),
                pending_unconsulted_count=sum(
                    c for st, c in status_counts.items() if st in unconsulted_set
                ),
            )
        return result

    async def list_by_filters(
        self,
        session: AsyncSession,
        *,
        clinic_id: UUID,
        session_id: UUID | None = None,
        session_ids: Sequence[UUID] | None = None,
        patient_id: UUID | None = None,
        patient_ids: Sequence[UUID] | None = None,
        statuses: Sequence[RegistrationStatus] | None = None,
    ) -> list[RegistrationModel]:
        stmt = select(RegistrationModel).where(RegistrationModel.clinic_id == clinic_id)
        if session_id is not None:
            stmt = stmt.where(RegistrationModel.session_id == session_id)
        if session_ids is not None:
            if not session_ids:
                return []
            stmt = stmt.where(RegistrationModel.session_id.in_(list(session_ids)))
        if patient_id is not None:
            stmt = stmt.where(RegistrationModel.patient_id == patient_id)
        if patient_ids is not None:
            if not patient_ids:
                return []
            stmt = stmt.where(RegistrationModel.patient_id.in_(list(patient_ids)))
        if statuses:
            stmt = stmt.where(RegistrationModel.status.in_([st.value for st in statuses]))
        stmt = stmt.order_by(
            RegistrationModel.queue_rank.asc(),
            RegistrationModel.sequence_no.asc(),
            RegistrationModel.created_at.asc(),
        )
        result = await session.execute(stmt)
        return list(result.scalars().all())

    async def list_unconsulted_for_suspension(
        self,
        session: AsyncSession,
        *,
        clinic_id: UUID,
        session_id: UUID,
    ) -> list[RegistrationModel]:
        """鎖定本診次所有尚未進入診間且未暫停之掛號（BOOKED/CHECKED_IN/SKIPPED），供停診批次轉暫停使用。"""
        stmt = (
            select(RegistrationModel)
            .where(
                RegistrationModel.clinic_id == clinic_id,
                RegistrationModel.session_id == session_id,
                RegistrationModel.status.in_(SUSPEND_ELIGIBLE_STATUS_VALUES),
            )
            .order_by(RegistrationModel.id.asc())
            .with_for_update()
        )
        result = await session.execute(stmt)
        return list(result.scalars().all())

    async def get_completed_patient_ids(
        self,
        session: AsyncSession,
        *,
        clinic_id: UUID,
        patient_ids: Sequence[UUID],
        exclude_registration_id: UUID | None = None,
    ) -> set[UUID]:
        """批次查詢本診所曾有 COMPLETED 紀錄之病人 ID 集合（供 VisitTypeClassifierPolicy 判定初／複診，TC-038）。"""
        unique_ids = list(set(patient_ids))
        if not unique_ids:
            return set()
        stmt = (
            select(RegistrationModel.patient_id)
            .where(
                RegistrationModel.clinic_id == clinic_id,
                RegistrationModel.patient_id.in_(unique_ids),
                RegistrationModel.status == RegistrationStatus.COMPLETED.value,
            )
            .distinct()
        )
        if exclude_registration_id is not None:
            stmt = stmt.where(RegistrationModel.id != exclude_registration_id)
        rows = (await session.execute(stmt)).scalars().all()
        return set(rows)

    async def create(
        self,
        session: AsyncSession,
        *,
        clinic_id: UUID,
        session_id: UUID,
        patient_id: UUID,
        sequence_no: int,
        queue_rank: int,
        registration_type: str,
        status: str,
        appointment_time: time | None,
        is_overbooked: bool,
        notes: str | None,
        created_by_user_id: UUID | None,
        created_by_name_snapshot: str,
        checked_in_at: datetime | None,
        actual_practitioner_id: UUID | None = None,
        actual_practitioner_name_snapshot: str | None = None,
        actual_practitioner_role_snapshot: str | None = None,
        visit_type_snapshot: str | None = None,
        consultation_started_at: datetime | None = None,
        completed_at: datetime | None = None,
        coverage_type: str = CoverageType.SELF_PAY.value,
    ) -> RegistrationModel:
        now = datetime.now(UTC)
        model = RegistrationModel(
            clinic_id=clinic_id,
            session_id=session_id,
            patient_id=patient_id,
            sequence_no=sequence_no,
            queue_rank=queue_rank,
            registration_type=registration_type,
            status=status,
            appointment_time=appointment_time,
            is_overbooked=is_overbooked,
            notes=notes,
            actual_practitioner_id=actual_practitioner_id,
            actual_practitioner_name_snapshot=actual_practitioner_name_snapshot,
            actual_practitioner_role_snapshot=actual_practitioner_role_snapshot,
            visit_type_snapshot=visit_type_snapshot,
            coverage_type=coverage_type,
            created_by_user_id=created_by_user_id,
            created_by_name_snapshot=created_by_name_snapshot,
            checked_in_at=checked_in_at,
            consultation_started_at=consultation_started_at,
            completed_at=completed_at,
            suspended_at=None,
            cancelled_at=None,
            cancelled_by_user_id=None,
            cancelled_by_name_snapshot=None,
            cancel_reason=None,
            no_show_at=None,
            external_source_system=None,
            external_source_id=None,
            created_at=now,
            updated_at=now,
        )
        session.add(model)
        await session.flush()
        return model

    async def save_reschedule(
        self,
        session: AsyncSession,
        *,
        registration: RegistrationModel,
        target_session_id: UUID,
        new_sequence_no: int,
        new_queue_rank: int,
        new_registration_type: str,
        new_status: str,
        new_appointment_time: time | None,
        new_checked_in_at: datetime | None,
        is_overbooked: bool,
    ) -> RegistrationModel:
        """原地更新同一筆 registrations 至目標診次與新號序（保留原 notes，對齊 02_03/D-06）。"""
        registration.session_id = target_session_id
        registration.sequence_no = new_sequence_no
        registration.queue_rank = new_queue_rank
        registration.registration_type = new_registration_type
        registration.status = new_status
        registration.appointment_time = new_appointment_time
        registration.checked_in_at = new_checked_in_at
        registration.is_overbooked = is_overbooked
        registration.suspended_at = None
        registration.updated_at = datetime.now(UTC)
        await session.flush()
        return registration

    async def mark_cancelled(
        self,
        session: AsyncSession,
        *,
        registration: RegistrationModel,
        cancelled_by_user_id: UUID,
        cancelled_by_name_snapshot: str,
        cancel_reason: str | None,
    ) -> RegistrationModel:
        """留痕標記 CANCELLED（嚴禁物理硬刪、不回填原診次號序，對齊 02_03/D-09）。"""
        now = datetime.now(UTC)
        registration.status = RegistrationStatus.CANCELLED.value
        registration.cancelled_at = now
        registration.cancelled_by_user_id = cancelled_by_user_id
        registration.cancelled_by_name_snapshot = cancelled_by_name_snapshot
        registration.cancel_reason = cancel_reason
        registration.updated_at = now
        await session.flush()
        return registration

    async def mark_suspended_pending_reschedule(
        self,
        session: AsyncSession,
        *,
        registrations: Sequence[RegistrationModel],
    ) -> int:
        """將目標未進診間掛號批次轉為 SUSPENDED_PENDING_RESCHEDULE 並記錄 suspended_at（對齊 02_03/D-04）。"""
        if not registrations:
            return 0
        now = datetime.now(UTC)
        for reg in registrations:
            reg.status = RegistrationStatus.SUSPENDED_PENDING_RESCHEDULE.value
            reg.suspended_at = now
            reg.updated_at = now
        await session.flush()
        return len(registrations)
