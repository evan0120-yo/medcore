from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from medhub_api.modules.registration.models.registration_reschedule_log_model import (
    RegistrationRescheduleLogModel,
)


class RegistrationRescheduleLogRepository:
    """registration_reschedule_logs 純存取層（僅新增與時間倒序查詢，不自行 commit，對齊 02_03/D-06）。"""

    async def create(
        self,
        session: AsyncSession,
        *,
        clinic_id: UUID,
        registration_id: UUID,
        from_session_id: UUID,
        from_sequence_no: int,
        from_status: str,
        from_session_summary_snapshot: str,
        to_session_id: UUID,
        to_sequence_no: int,
        to_status: str,
        to_session_summary_snapshot: str,
        is_overbooked: bool,
        reason: str | None,
        actor_user_id: UUID,
        actor_name_snapshot: str,
    ) -> RegistrationRescheduleLogModel:
        model = RegistrationRescheduleLogModel(
            clinic_id=clinic_id,
            registration_id=registration_id,
            from_session_id=from_session_id,
            from_sequence_no=from_sequence_no,
            from_status=from_status,
            from_session_summary_snapshot=from_session_summary_snapshot,
            to_session_id=to_session_id,
            to_sequence_no=to_sequence_no,
            to_status=to_status,
            to_session_summary_snapshot=to_session_summary_snapshot,
            is_overbooked=is_overbooked,
            reason=reason,
            actor_user_id=actor_user_id,
            actor_name_snapshot=actor_name_snapshot,
            created_at=datetime.now(UTC),
        )
        session.add(model)
        await session.flush()
        return model

    async def list_by_registration_id(
        self,
        session: AsyncSession,
        *,
        clinic_id: UUID,
        registration_id: UUID,
    ) -> list[RegistrationRescheduleLogModel]:
        stmt = (
            select(RegistrationRescheduleLogModel)
            .where(
                RegistrationRescheduleLogModel.clinic_id == clinic_id,
                RegistrationRescheduleLogModel.registration_id == registration_id,
            )
            .order_by(
                RegistrationRescheduleLogModel.created_at.desc(),
                RegistrationRescheduleLogModel.id.desc(),
            )
        )
        result = await session.execute(stmt)
        return list(result.scalars().all())
