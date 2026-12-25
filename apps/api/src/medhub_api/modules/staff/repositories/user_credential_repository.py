from collections.abc import Sequence
from uuid import UUID

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from medhub_api.modules.staff.enums.credential_type import CredentialType
from medhub_api.modules.staff.models.user_credential_model import UserCredentialModel


class UserCredentialRepository:
    """user_credentials 正規化憑證表純存取層（不自行 commit）。"""

    async def find_by_clinic_type_and_hash(
        self,
        session: AsyncSession,
        *,
        clinic_id: UUID,
        credential_type: CredentialType,
        credential_hash: str,
    ) -> UserCredentialModel | None:
        stmt = select(UserCredentialModel).where(
            UserCredentialModel.clinic_id == clinic_id,
            UserCredentialModel.credential_type == credential_type.value,
            UserCredentialModel.credential_hash == credential_hash,
        )
        result = await session.execute(stmt)
        return result.scalar_one_or_none()

    async def find_latest_badge_for_user(
        self,
        session: AsyncSession,
        *,
        user_id: UUID,
        credential_type: CredentialType = CredentialType.STAFF_BADGE,
    ) -> UserCredentialModel | None:
        stmt = (
            select(UserCredentialModel)
            .where(
                UserCredentialModel.user_id == user_id,
                UserCredentialModel.credential_type == credential_type.value,
            )
            .order_by(UserCredentialModel.created_at.desc())
            .limit(1)
        )
        result = await session.execute(stmt)
        return result.scalar_one_or_none()

    async def list_badges_for_users(
        self,
        session: AsyncSession,
        *,
        user_ids: Sequence[UUID],
        credential_type: CredentialType = CredentialType.STAFF_BADGE,
    ) -> dict[UUID, UserCredentialModel]:
        if not user_ids:
            return {}
        stmt = (
            select(UserCredentialModel)
            .where(
                UserCredentialModel.user_id.in_(list(user_ids)),
                UserCredentialModel.credential_type == credential_type.value,
            )
            .order_by(UserCredentialModel.created_at.desc())
        )
        result = await session.execute(stmt)
        mapping: dict[UUID, UserCredentialModel] = {}
        for cred in result.scalars().all():
            mapping.setdefault(cred.user_id, cred)
        return mapping

    async def create(
        self,
        session: AsyncSession,
        *,
        clinic_id: UUID,
        user_id: UUID,
        credential_type: CredentialType,
        credential_hash: str,
        display_hint: str,
    ) -> UserCredentialModel:
        """建立單筆員工憑證紀錄（僅存雜湊與末 4 碼提示）。"""
        credential = UserCredentialModel(
            clinic_id=clinic_id,
            user_id=user_id,
            credential_type=credential_type.value,
            credential_hash=credential_hash,
            display_hint=display_hint,
        )
        session.add(credential)
        await session.flush()
        return credential

    async def delete_for_user(
        self,
        session: AsyncSession,
        *,
        user_id: UUID,
        credential_type: CredentialType | None = None,
    ) -> list[str]:
        """物理刪除指定帳號之憑證並回傳原 display_hint 清單（實體卡即時可回收重綁，對齊 D-13）。"""
        stmt = select(UserCredentialModel).where(UserCredentialModel.user_id == user_id)
        if credential_type is not None:
            stmt = stmt.where(UserCredentialModel.credential_type == credential_type.value)
        existing = list((await session.execute(stmt)).scalars().all())
        if not existing:
            return []

        hints = [row.display_hint for row in existing]
        del_stmt = delete(UserCredentialModel).where(UserCredentialModel.user_id == user_id)
        if credential_type is not None:
            del_stmt = del_stmt.where(UserCredentialModel.credential_type == credential_type.value)
        await session.execute(del_stmt)
        await session.flush()
        return hints
