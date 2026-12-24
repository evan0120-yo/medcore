from datetime import datetime
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from medhub_api.common.enums.account_scope import AccountScope
from medhub_api.common.enums.clinic_role import ClinicRole
from medhub_api.modules.staff.models.user_model import UserModel
from medhub_api.modules.staff.models.user_role_model import UserRoleModel


class UserRepository:
    """users 資料表純存取層（嚴禁硬刪除、不自行 commit）。"""

    async def get_by_id(self, session: AsyncSession, user_id: UUID) -> UserModel | None:
        stmt = select(UserModel).where(UserModel.id == user_id)
        result = await session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_by_clinic_and_email(
        self,
        session: AsyncSession,
        *,
        clinic_id: UUID,
        normalized_email: str,
    ) -> UserModel | None:
        stmt = select(UserModel).where(
            UserModel.account_scope == AccountScope.CLINIC.value,
            UserModel.clinic_id == clinic_id,
            UserModel.email == normalized_email,
        )
        result = await session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_platform_by_email(
        self,
        session: AsyncSession,
        *,
        normalized_email: str,
    ) -> UserModel | None:
        stmt = select(UserModel).where(
            UserModel.account_scope == AccountScope.PLATFORM.value,
            UserModel.email == normalized_email,
        )
        result = await session.execute(stmt)
        return result.scalar_one_or_none()

    async def has_any_platform_admin(self, session: AsyncSession) -> bool:
        stmt = (
            select(UserModel.id)
            .where(UserModel.account_scope == AccountScope.PLATFORM.value)
            .limit(1)
        )
        result = await session.execute(stmt)
        return result.scalar_one_or_none() is not None

    async def list_clinic_owners(
        self,
        session: AsyncSession,
        *,
        clinic_id: UUID,
    ) -> list[UserModel]:
        """嚴格僅查詢指定診所中具備 CLINIC_OWNER 角色之帳號（對齊 D-29）。"""
        stmt = (
            select(UserModel)
            .join(UserRoleModel, UserRoleModel.user_id == UserModel.id)
            .where(
                UserModel.account_scope == AccountScope.CLINIC.value,
                UserModel.clinic_id == clinic_id,
                UserRoleModel.role == ClinicRole.CLINIC_OWNER.value,
            )
            .order_by(UserModel.created_at.asc())
        )
        result = await session.execute(stmt)
        return list(result.scalars().all())

    async def create(
        self,
        session: AsyncSession,
        *,
        account_scope: AccountScope,
        clinic_id: UUID | None,
        normalized_email: str,
        display_name: str,
        password_hash: str | None,
        must_change_password: bool = False,
        preferred_locale: str | None = None,
        is_active: bool = True,
    ) -> UserModel:
        user = UserModel(
            account_scope=account_scope.value,
            clinic_id=clinic_id,
            email=normalized_email,
            display_name=display_name,
            password_hash=password_hash,
            must_change_password=must_change_password,
            preferred_locale=preferred_locale,
            is_active=is_active,
        )
        session.add(user)
        await session.flush()
        return user

    async def update_password(
        self,
        session: AsyncSession,
        *,
        user: UserModel,
        password_hash: str,
        must_change_password: bool,
        password_rescue_expires_at: datetime | None = None,
        update_rescue_expiry: bool = False,
    ) -> UserModel:
        user.password_hash = password_hash
        user.must_change_password = must_change_password
        if update_rescue_expiry:
            user.password_rescue_expires_at = password_rescue_expires_at
        await session.flush()
        return user

    async def update_preferred_locale(
        self,
        session: AsyncSession,
        *,
        user: UserModel,
        preferred_locale: str,
    ) -> UserModel:
        user.preferred_locale = preferred_locale
        await session.flush()
        return user
