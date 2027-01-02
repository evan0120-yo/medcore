from datetime import UTC, date, datetime, time
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from medhub_api.modules.schedule.enums.schedule_enums import SessionStatus
from medhub_api.modules.schedule.models.clinic_session_model import ClinicSessionModel


class ClinicSessionRepository:
    """clinic_sessions 資料表純存取層（不自行 commit，對齊 02_02/D-02、D-05、D-07）。"""

    async def list_by_clinic_and_range(
        self,
        session: AsyncSession,
        *,
        clinic_id: UUID,
        start_date: date,
        end_date: date,
        room_id: UUID | None = None,
        practitioner_id: UUID | None = None,
        status: SessionStatus | None = None,
        exclude_suspended: bool = False,
    ) -> list[ClinicSessionModel]:
        stmt = select(ClinicSessionModel).where(
            ClinicSessionModel.clinic_id == clinic_id,
            ClinicSessionModel.session_date >= start_date,
            ClinicSessionModel.session_date <= end_date,
        )
        if room_id is not None:
            stmt = stmt.where(ClinicSessionModel.room_id == room_id)
        if practitioner_id is not None:
            stmt = stmt.where(ClinicSessionModel.practitioner_id == practitioner_id)
        if status is not None:
            stmt = stmt.where(ClinicSessionModel.status == status.value)
        if exclude_suspended:
            stmt = stmt.where(ClinicSessionModel.status != SessionStatus.SUSPENDED.value)
        stmt = stmt.order_by(
            ClinicSessionModel.session_date.asc(),
            ClinicSessionModel.start_time.asc(),
            ClinicSessionModel.room_name_snapshot.asc(),
            ClinicSessionModel.created_at.asc(),
        )
        result = await session.execute(stmt)
        return list(result.scalars().all())

    async def get_by_id(
        self,
        session: AsyncSession,
        *,
        clinic_id: UUID,
        session_id: UUID,
    ) -> ClinicSessionModel | None:
        stmt = select(ClinicSessionModel).where(
            ClinicSessionModel.clinic_id == clinic_id,
            ClinicSessionModel.id == session_id,
        )
        result = await session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_by_id_for_update(
        self,
        session: AsyncSession,
        *,
        clinic_id: UUID,
        session_id: UUID,
    ) -> ClinicSessionModel | None:
        stmt = (
            select(ClinicSessionModel)
            .where(
                ClinicSessionModel.clinic_id == clinic_id,
                ClinicSessionModel.id == session_id,
            )
            .with_for_update()
        )
        result = await session.execute(stmt)
        return result.scalar_one_or_none()

    async def find_overlapping_in_room(
        self,
        session: AsyncSession,
        *,
        clinic_id: UUID,
        room_id: UUID,
        starts_at: datetime,
        ends_at: datetime,
        exclude_session_id: UUID | None = None,
    ) -> list[ClinicSessionModel]:
        """查詢同診間於半開區間 [starts_at, ends_at) 內重疊之非停診診次（應用層預檢，DB EXCLUDE 兜底）。"""
        stmt = select(ClinicSessionModel).where(
            ClinicSessionModel.clinic_id == clinic_id,
            ClinicSessionModel.room_id == room_id,
            ClinicSessionModel.status != SessionStatus.SUSPENDED.value,
            ClinicSessionModel.starts_at < ends_at,
            ClinicSessionModel.ends_at > starts_at,
        )
        if exclude_session_id is not None:
            stmt = stmt.where(ClinicSessionModel.id != exclude_session_id)
        stmt = stmt.order_by(ClinicSessionModel.starts_at.asc())
        result = await session.execute(stmt)
        return list(result.scalars().all())

    async def find_overlapping_for_practitioner(
        self,
        session: AsyncSession,
        *,
        clinic_id: UUID,
        practitioner_id: UUID,
        starts_at: datetime,
        ends_at: datetime,
        exclude_session_id: UUID | None = None,
    ) -> list[ClinicSessionModel]:
        """查詢同主診人員於同時段之其他非停診診次（僅供組裝軟提示，絕不硬阻擋，對齊 02_02/D-05）。"""
        stmt = select(ClinicSessionModel).where(
            ClinicSessionModel.clinic_id == clinic_id,
            ClinicSessionModel.practitioner_id == practitioner_id,
            ClinicSessionModel.status != SessionStatus.SUSPENDED.value,
            ClinicSessionModel.starts_at < ends_at,
            ClinicSessionModel.ends_at > starts_at,
        )
        if exclude_session_id is not None:
            stmt = stmt.where(ClinicSessionModel.id != exclude_session_id)
        stmt = stmt.order_by(ClinicSessionModel.starts_at.asc())
        result = await session.execute(stmt)
        return list(result.scalars().all())

    async def create(
        self,
        session: AsyncSession,
        *,
        clinic_id: UUID,
        session_date: date,
        room_id: UUID,
        room_name_snapshot: str,
        shift_template_id: UUID | None,
        shift_name_snapshot: str,
        start_time: time,
        end_time: time,
        starts_at: datetime,
        ends_at: datetime,
        practitioner_id: UUID,
        practitioner_name_snapshot: str,
        practitioner_role_snapshot: str,
        max_quota: int | None,
        source_weekly_template_id: UUID | None,
        notes: str | None,
    ) -> ClinicSessionModel:
        now = datetime.now(UTC)
        model = ClinicSessionModel(
            clinic_id=clinic_id,
            session_date=session_date,
            room_id=room_id,
            room_name_snapshot=room_name_snapshot,
            shift_template_id=shift_template_id,
            shift_name_snapshot=shift_name_snapshot,
            start_time=start_time,
            end_time=end_time,
            starts_at=starts_at,
            ends_at=ends_at,
            practitioner_id=practitioner_id,
            practitioner_name_snapshot=practitioner_name_snapshot,
            practitioner_role_snapshot=practitioner_role_snapshot,
            max_quota=max_quota,
            next_sequence_no=0,
            status=SessionStatus.OPEN.value,
            source_weekly_template_id=source_weekly_template_id,
            notes=notes,
            suspended_at=None,
            suspend_reason=None,
            closed_at=None,
            created_at=now,
            updated_at=now,
        )
        session.add(model)
        await session.flush()
        return model

    async def update_quota_and_notes(
        self,
        session: AsyncSession,
        *,
        clinic_session: ClinicSessionModel,
        max_quota: int | None,
        notes: str | None,
    ) -> ClinicSessionModel:
        clinic_session.max_quota = max_quota
        clinic_session.notes = notes
        clinic_session.updated_at = datetime.now(UTC)
        await session.flush()
        return clinic_session

    async def substitute_practitioner(
        self,
        session: AsyncSession,
        *,
        clinic_session: ClinicSessionModel,
        practitioner_id: UUID,
        practitioner_name_snapshot: str,
        practitioner_role_snapshot: str,
    ) -> ClinicSessionModel:
        clinic_session.practitioner_id = practitioner_id
        clinic_session.practitioner_name_snapshot = practitioner_name_snapshot
        clinic_session.practitioner_role_snapshot = practitioner_role_snapshot
        clinic_session.updated_at = datetime.now(UTC)
        await session.flush()
        return clinic_session

    async def suspend(
        self,
        session: AsyncSession,
        *,
        clinic_session: ClinicSessionModel,
        reason: str | None,
    ) -> ClinicSessionModel:
        now = datetime.now(UTC)
        clinic_session.status = SessionStatus.SUSPENDED.value
        clinic_session.suspended_at = now
        clinic_session.suspend_reason = reason
        clinic_session.updated_at = now
        await session.flush()
        return clinic_session
