from collections.abc import Sequence
from uuid import UUID

from sqlalchemy import select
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
