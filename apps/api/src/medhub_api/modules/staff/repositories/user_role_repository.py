from collections.abc import Sequence
from uuid import UUID

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from medhub_api.common.enums.clinic_role import ClinicRole
from medhub_api.modules.staff.models.user_role_model import UserRoleModel


class UserRoleRepository:
    """user_roles 關聯表純存取層（不自行 commit）。"""

    async def list_roles_by_user_id(
        self,
        session: AsyncSession,
        user_id: UUID,
    ) -> list[ClinicRole]:
        stmt = select(UserRoleModel.role).where(UserRoleModel.user_id == user_id)
        result = await session.execute(stmt)
        return [ClinicRole(row) for row in result.scalars().all()]

    async def list_roles_by_user_ids(
        self,
        session: AsyncSession,
        user_ids: Sequence[UUID],
    ) -> dict[UUID, list[ClinicRole]]:
        if not user_ids:
            return {}
        stmt = select(UserRoleModel).where(UserRoleModel.user_id.in_(list(user_ids)))
        result = await session.execute(stmt)
        mapping: dict[UUID, list[ClinicRole]] = {}
        for row in result.scalars().all():
            mapping.setdefault(row.user_id, []).append(ClinicRole(row.role))
        return mapping

    async def add_roles(
        self,
        session: AsyncSession,
        *,
        user_id: UUID,
        roles: Sequence[ClinicRole],
    ) -> list[UserRoleModel]:
        created: list[UserRoleModel] = []
        for role in roles:
            record = UserRoleModel(user_id=user_id, role=role.value)
            session.add(record)
            created.append(record)
        await session.flush()
        return created

    async def replace_roles(
        self,
        session: AsyncSession,
        *,
        user_id: UUID,
        roles: Sequence[ClinicRole],
    ) -> list[UserRoleModel]:
        """整組替換指定帳號之角色清單（須於單一交易內執行）。"""
        await session.execute(delete(UserRoleModel).where(UserRoleModel.user_id == user_id))
        await session.flush()
        return await self.add_roles(session, user_id=user_id, roles=roles)
