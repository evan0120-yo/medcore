from datetime import UTC, datetime, time
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from medhub_api.modules.schedule.enums.schedule_enums import DEFAULT_SHIFT_TEMPLATES
from medhub_api.modules.schedule.models.shift_template_model import ShiftTemplateModel


class ShiftTemplateRepository:
    """shift_templates 資料表純存取層（嚴禁物理硬刪除、不自行 commit，對齊 02_02/D-02、D-03）。"""

    async def count_all_by_clinic(
        self,
        session: AsyncSession,
        *,
        clinic_id: UUID,
    ) -> int:
        """計算本診所全部班別筆數（含已停用；僅全表為 0 時才懶初始化預設三班）。"""
        stmt = select(func.count(ShiftTemplateModel.id)).where(
            ShiftTemplateModel.clinic_id == clinic_id
        )
        result = await session.execute(stmt)
        return int(result.scalar_one())

    async def list_by_clinic(
        self,
        session: AsyncSession,
        *,
        clinic_id: UUID,
        include_inactive: bool = True,
    ) -> list[ShiftTemplateModel]:
        stmt = select(ShiftTemplateModel).where(ShiftTemplateModel.clinic_id == clinic_id)
        if not include_inactive:
            stmt = stmt.where(ShiftTemplateModel.is_active.is_(True))
        stmt = stmt.order_by(
            ShiftTemplateModel.start_time.asc(),
            ShiftTemplateModel.sort_order.asc(),
            ShiftTemplateModel.created_at.asc(),
            ShiftTemplateModel.id.asc(),
        )
        result = await session.execute(stmt)
        return list(result.scalars().all())

    async def list_by_ids(
        self,
        session: AsyncSession,
        *,
        clinic_id: UUID,
        shift_template_ids: list[UUID],
    ) -> dict[UUID, ShiftTemplateModel]:
        if not shift_template_ids:
            return {}
        stmt = select(ShiftTemplateModel).where(
            ShiftTemplateModel.clinic_id == clinic_id,
            ShiftTemplateModel.id.in_(shift_template_ids),
        )
        result = await session.execute(stmt)
        return {item.id: item for item in result.scalars().all()}

    async def get_by_id(
        self,
        session: AsyncSession,
        *,
        clinic_id: UUID,
        shift_template_id: UUID,
    ) -> ShiftTemplateModel | None:
        stmt = select(ShiftTemplateModel).where(
            ShiftTemplateModel.clinic_id == clinic_id,
            ShiftTemplateModel.id == shift_template_id,
        )
        result = await session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_by_id_for_update(
        self,
        session: AsyncSession,
        *,
        clinic_id: UUID,
        shift_template_id: UUID,
    ) -> ShiftTemplateModel | None:
        stmt = (
            select(ShiftTemplateModel)
            .where(
                ShiftTemplateModel.clinic_id == clinic_id,
                ShiftTemplateModel.id == shift_template_id,
            )
            .with_for_update()
        )
        result = await session.execute(stmt)
        return result.scalar_one_or_none()

    async def find_active_by_normalized_name(
        self,
        session: AsyncSession,
        *,
        clinic_id: UUID,
        normalized_name: str,
        exclude_shift_id: UUID | None = None,
    ) -> ShiftTemplateModel | None:
        stmt = select(ShiftTemplateModel).where(
            ShiftTemplateModel.clinic_id == clinic_id,
            ShiftTemplateModel.is_active.is_(True),
            func.lower(func.btrim(ShiftTemplateModel.name)) == normalized_name,
        )
        if exclude_shift_id is not None:
            stmt = stmt.where(ShiftTemplateModel.id != exclude_shift_id)
        result = await session.execute(stmt)
        return result.scalar_one_or_none()

    async def ensure_defaults_for_clinic(
        self,
        session: AsyncSession,
        *,
        clinic_id: UUID,
    ) -> list[ShiftTemplateModel]:
        """僅當該診所 shift_templates 全表為 0（含已停用）時，冪等建立早／午／晚三段預設範本。"""
        total = await self.count_all_by_clinic(session, clinic_id=clinic_id)
        if total > 0:
            return []
        now = datetime.now(UTC)
        created: list[ShiftTemplateModel] = []
        for spec in DEFAULT_SHIFT_TEMPLATES:
            model = ShiftTemplateModel(
                clinic_id=clinic_id,
                code=spec.code,
                name=spec.name,
                start_time=spec.start_time,
                end_time=spec.end_time,
                overlap_priority=spec.overlap_priority,
                sort_order=spec.sort_order,
                is_active=True,
                created_at=now,
                updated_at=now,
            )
            session.add(model)
            created.append(model)
        await session.flush()
        return created

    async def create(
        self,
        session: AsyncSession,
        *,
        clinic_id: UUID,
        name: str,
        start_time: time,
        end_time: time,
        overlap_priority: int,
        sort_order: int,
        code: str | None = None,
    ) -> ShiftTemplateModel:
        now = datetime.now(UTC)
        model = ShiftTemplateModel(
            clinic_id=clinic_id,
            code=code,
            name=name,
            start_time=start_time,
            end_time=end_time,
            overlap_priority=overlap_priority,
            sort_order=sort_order,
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
        shift: ShiftTemplateModel,
        name: str,
        start_time: time,
        end_time: time,
        overlap_priority: int,
        sort_order: int,
        is_active: bool,
    ) -> ShiftTemplateModel:
        shift.name = name
        shift.start_time = start_time
        shift.end_time = end_time
        shift.overlap_priority = overlap_priority
        shift.sort_order = sort_order
        shift.is_active = is_active
        shift.updated_at = datetime.now(UTC)
        await session.flush()
        return shift

    async def update_overlap_priorities(
        self,
        session: AsyncSession,
        *,
        updates: list[tuple[ShiftTemplateModel, int]],
    ) -> None:
        now = datetime.now(UTC)
        for shift, new_priority in updates:
            shift.overlap_priority = new_priority
            shift.updated_at = now
        await session.flush()
