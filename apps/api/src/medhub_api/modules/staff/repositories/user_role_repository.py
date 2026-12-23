from collections.abc import Sequence
from uuid import UUID

from sqlalchemy import select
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
