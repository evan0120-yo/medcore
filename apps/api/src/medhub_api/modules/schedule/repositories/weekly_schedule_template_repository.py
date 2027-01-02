from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from medhub_api.modules.schedule.models.weekly_schedule_template_model import (
    WeeklyScheduleTemplateModel,
)


class WeeklyScheduleTemplateRepository:
    """weekly_schedule_templates 資料表純存取層（不自行 commit，對齊 02_02/D-06）。"""

    async def list_by_clinic(
        self,
        session: AsyncSession,
        *,
        clinic_id: UUID,
        only_active: bool = False,
    ) -> list[WeeklyScheduleTemplateModel]:
        stmt = select(WeeklyScheduleTemplateModel).where(
            WeeklyScheduleTemplateModel.clinic_id == clinic_id
        )
        if only_active:
            stmt = stmt.where(WeeklyScheduleTemplateModel.is_active.is_(True))
        stmt = stmt.order_by(
            WeeklyScheduleTemplateModel.day_of_week.asc(),
            WeeklyScheduleTemplateModel.created_at.asc(),
            WeeklyScheduleTemplateModel.id.asc(),
        )
        result = await session.execute(stmt)
        return list(result.scalars().all())

    async def get_by_id(
        self,
        session: AsyncSession,
        *,
        clinic_id: UUID,
        template_id: UUID,
    ) -> WeeklyScheduleTemplateModel | None:
        stmt = select(WeeklyScheduleTemplateModel).where(
            WeeklyScheduleTemplateModel.clinic_id == clinic_id,
            WeeklyScheduleTemplateModel.id == template_id,
        )
        result = await session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_by_id_for_update(
        self,
        session: AsyncSession,
        *,
        clinic_id: UUID,
        template_id: UUID,
    ) -> WeeklyScheduleTemplateModel | None:
        stmt = (
            select(WeeklyScheduleTemplateModel)
            .where(
                WeeklyScheduleTemplateModel.clinic_id == clinic_id,
                WeeklyScheduleTemplateModel.id == template_id,
            )
            .with_for_update()
        )
        result = await session.execute(stmt)
        return result.scalar_one_or_none()

    async def find_active_duplicate(
        self,
        session: AsyncSession,
        *,
        clinic_id: UUID,
        day_of_week: int,
        shift_template_id: UUID,
        room_id: UUID,
        exclude_template_id: UUID | None = None,
    ) -> WeeklyScheduleTemplateModel | None:
        stmt = select(WeeklyScheduleTemplateModel).where(
            WeeklyScheduleTemplateModel.clinic_id == clinic_id,
            WeeklyScheduleTemplateModel.is_active.is_(True),
            WeeklyScheduleTemplateModel.day_of_week == day_of_week,
            WeeklyScheduleTemplateModel.shift_template_id == shift_template_id,
            WeeklyScheduleTemplateModel.room_id == room_id,
        )
        if exclude_template_id is not None:
            stmt = stmt.where(WeeklyScheduleTemplateModel.id != exclude_template_id)
        result = await session.execute(stmt)
        return result.scalar_one_or_none()

    async def create(
        self,
        session: AsyncSession,
        *,
        clinic_id: UUID,
        day_of_week: int,
        shift_template_id: UUID,
        room_id: UUID,
        practitioner_id: UUID,
        default_max_quota: int | None,
        notes: str | None,
    ) -> WeeklyScheduleTemplateModel:
        now = datetime.now(UTC)
        model = WeeklyScheduleTemplateModel(
            clinic_id=clinic_id,
            day_of_week=day_of_week,
            shift_template_id=shift_template_id,
            room_id=room_id,
            practitioner_id=practitioner_id,
            default_max_quota=default_max_quota,
            notes=notes,
            is_active=True,
            created_at=now,
            updated_at=now,
        )
        session.add(model)
        await session.flush()
        return model

    async def update(
        self,
        session: AsyncSession,
        *,
        template: WeeklyScheduleTemplateModel,
        day_of_week: int,
        shift_template_id: UUID,
        room_id: UUID,
        practitioner_id: UUID,
        default_max_quota: int | None,
        notes: str | None,
        is_active: bool,
    ) -> WeeklyScheduleTemplateModel:
        template.day_of_week = day_of_week
        template.shift_template_id = shift_template_id
        template.room_id = room_id
        template.practitioner_id = practitioner_id
        template.default_max_quota = default_max_quota
        template.notes = notes
        template.is_active = is_active
        template.updated_at = datetime.now(UTC)
        await session.flush()
        return template

    async def delete(
        self,
        session: AsyncSession,
        *,
        template: WeeklyScheduleTemplateModel,
    ) -> None:
        """移除週表範本（clinic_sessions.source_weekly_template_id 走 ON DELETE SET NULL）。"""
        await session.delete(template)
        await session.flush()
