from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from medhub_api.modules.clinic.models.clinic_model import ClinicModel


class ClinicRepository:
    """診所資料表純存取層（不含業務邏輯、不自行 commit）。"""

    async def get_default_clinic(self, session: AsyncSession) -> ClinicModel | None:
        """取得 Phase 1 單診所預設主檔（依建立時間取最早一筆）。"""
        stmt = select(ClinicModel).order_by(ClinicModel.created_at.asc()).limit(1)
        result = await session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_by_id(self, session: AsyncSession, clinic_id: UUID) -> ClinicModel | None:
        """依主鍵查詢診所主檔。"""
        stmt = select(ClinicModel).where(ClinicModel.id == clinic_id)
        result = await session.execute(stmt)
        return result.scalar_one_or_none()

    async def create(
        self,
        session: AsyncSession,
        *,
        name: str,
        default_locale: str,
        address: str = "",
        phone: str = "",
        allow_password_login: bool = True,
        allow_badge_login: bool = True,
    ) -> ClinicModel:
        """建立單診所主檔（由部署初始化腳本或交易 UseCase 呼叫）。"""
        clinic = ClinicModel(
            name=name,
            address=address,
            phone=phone,
            default_locale=default_locale,
            allow_password_login=allow_password_login,
            allow_badge_login=allow_badge_login,
        )
        session.add(clinic)
        await session.flush()
        return clinic
