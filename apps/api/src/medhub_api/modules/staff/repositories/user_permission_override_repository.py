from collections.abc import Sequence
from uuid import UUID

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from medhub_api.common.security.permissions import Permission, PermissionOverrideEffect
from medhub_api.modules.staff.models.user_permission_override_model import (
    UserPermissionOverrideModel,
)


class UserPermissionOverrideRepository:
    """user_permission_overrides 個人權限差集表純存取層（不自行 commit）。"""

    async def list_by_user_id(
        self,
        session: AsyncSession,
        user_id: UUID,
    ) -> list[tuple[Permission, PermissionOverrideEffect]]:
        stmt = (
            select(UserPermissionOverrideModel)
            .where(UserPermissionOverrideModel.user_id == user_id)
            .order_by(UserPermissionOverrideModel.permission.asc())
        )
        result = await session.execute(stmt)
        return [
            (Permission(row.permission), PermissionOverrideEffect(row.effect))
            for row in result.scalars().all()
        ]

    async def list_by_user_ids(
        self,
        session: AsyncSession,
        user_ids: Sequence[UUID],
    ) -> dict[UUID, list[tuple[Permission, PermissionOverrideEffect]]]:
        if not user_ids:
            return {}
        stmt = (
            select(UserPermissionOverrideModel)
            .where(UserPermissionOverrideModel.user_id.in_(list(user_ids)))
            .order_by(UserPermissionOverrideModel.permission.asc())
        )
        result = await session.execute(stmt)
        mapping: dict[UUID, list[tuple[Permission, PermissionOverrideEffect]]] = {}
        for row in result.scalars().all():
            mapping.setdefault(row.user_id, []).append(
                (Permission(row.permission), PermissionOverrideEffect(row.effect))
            )
        return mapping

    async def replace_for_user(
        self,
        session: AsyncSession,
        *,
        clinic_id: UUID,
        user_id: UUID,
        overrides: Sequence[tuple[Permission, PermissionOverrideEffect]],
    ) -> list[UserPermissionOverrideModel]:
        """整組覆寫指定帳號之個人權限差集（先刪舊列再寫入新差集，須於單一交易內執行）。"""
        await session.execute(
            delete(UserPermissionOverrideModel).where(
                UserPermissionOverrideModel.user_id == user_id
            )
        )
        await session.flush()

        created: list[UserPermissionOverrideModel] = []
        for permission, effect in overrides:
            record = UserPermissionOverrideModel(
                clinic_id=clinic_id,
                user_id=user_id,
                permission=permission.value,
                effect=effect.value,
            )
            session.add(record)
            created.append(record)
        await session.flush()
        return created
