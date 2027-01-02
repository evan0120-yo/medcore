from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from medhub_api.modules.schedule.models.clinic_room_model import ClinicRoomModel


class ClinicRoomRepository:
    """clinic_rooms 資料表純存取層（嚴禁物理硬刪除、不自行 commit，對齊 02_02/D-02）。"""

    async def list_by_clinic(
        self,
        session: AsyncSession,
        *,
        clinic_id: UUID,
        include_inactive: bool = True,
    ) -> list[ClinicRoomModel]:
        stmt = select(ClinicRoomModel).where(ClinicRoomModel.clinic_id == clinic_id)
        if not include_inactive:
            stmt = stmt.where(ClinicRoomModel.is_active.is_(True))
        stmt = stmt.order_by(
            ClinicRoomModel.sort_order.asc(),
            ClinicRoomModel.created_at.asc(),
            ClinicRoomModel.id.asc(),
        )
        result = await session.execute(stmt)
        return list(result.scalars().all())

    async def list_by_ids(
        self,
        session: AsyncSession,
        *,
        clinic_id: UUID,
        room_ids: list[UUID],
    ) -> dict[UUID, ClinicRoomModel]:
        if not room_ids:
            return {}
        stmt = select(ClinicRoomModel).where(
            ClinicRoomModel.clinic_id == clinic_id,
            ClinicRoomModel.id.in_(room_ids),
        )
        result = await session.execute(stmt)
        return {room.id: room for room in result.scalars().all()}

    async def get_by_id(
        self,
        session: AsyncSession,
        *,
        clinic_id: UUID,
        room_id: UUID,
    ) -> ClinicRoomModel | None:
        stmt = select(ClinicRoomModel).where(
            ClinicRoomModel.clinic_id == clinic_id,
            ClinicRoomModel.id == room_id,
        )
        result = await session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_by_id_for_update(
        self,
        session: AsyncSession,
        *,
        clinic_id: UUID,
        room_id: UUID,
    ) -> ClinicRoomModel | None:
        stmt = (
            select(ClinicRoomModel)
            .where(
                ClinicRoomModel.clinic_id == clinic_id,
                ClinicRoomModel.id == room_id,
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
        exclude_room_id: UUID | None = None,
    ) -> ClinicRoomModel | None:
        stmt = select(ClinicRoomModel).where(
            ClinicRoomModel.clinic_id == clinic_id,
            ClinicRoomModel.is_active.is_(True),
            func.lower(func.btrim(ClinicRoomModel.name)) == normalized_name,
        )
        if exclude_room_id is not None:
            stmt = stmt.where(ClinicRoomModel.id != exclude_room_id)
        result = await session.execute(stmt)
        return result.scalar_one_or_none()

    async def create(
        self,
        session: AsyncSession,
        *,
        clinic_id: UUID,
        name: str,
        room_code: str | None,
        description: str | None,
        sort_order: int,
    ) -> ClinicRoomModel:
        now = datetime.now(UTC)
        room = ClinicRoomModel(
            clinic_id=clinic_id,
            name=name,
            room_code=room_code,
            description=description,
            sort_order=sort_order,
            is_active=True,
            created_at=now,
            updated_at=now,
        )
        session.add(room)
        await session.flush()
        return room

    async def update(
        self,
        session: AsyncSession,
        *,
        room: ClinicRoomModel,
        name: str,
        room_code: str | None,
        description: str | None,
        sort_order: int,
        is_active: bool,
    ) -> ClinicRoomModel:
        room.name = name
        room.room_code = room_code
        room.description = description
        room.sort_order = sort_order
        room.is_active = is_active
        room.updated_at = datetime.now(UTC)
        await session.flush()
        return room
