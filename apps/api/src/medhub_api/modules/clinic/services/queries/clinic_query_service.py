from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from medhub_api.common.db.unit_of_work import UnitOfWork
from medhub_api.common.enums.error_code import ErrorCode
from medhub_api.common.enums.locale import Locale
from medhub_api.common.exceptions.business_exception import BusinessException
from medhub_api.modules.clinic.dto.clinic_summary_dto import ClinicSummaryDto
from medhub_api.modules.clinic.models.clinic_model import ClinicModel
from medhub_api.modules.clinic.repositories.clinic_repository import ClinicRepository


def _to_summary_dto(model: ClinicModel) -> ClinicSummaryDto:
    return ClinicSummaryDto(
        id=model.id,
        name=model.name,
        default_locale=Locale(model.default_locale),
        allow_password_login=model.allow_password_login,
        allow_badge_login=model.allow_badge_login,
    )


class ClinicQueryService:
    """診所唯讀查詢服務：供 auth、platform 等跨 Boundary 安全查詢單診所政策與預設語系（對齊 D-19）。"""

    def __init__(self, uow: UnitOfWork, clinic_repository: ClinicRepository) -> None:
        self._uow = uow
        self._clinic_repository = clinic_repository

    async def get_default_clinic(
        self,
        *,
        session: AsyncSession | None = None,
    ) -> ClinicSummaryDto:
        """取得 Phase 1 預設單診所摘要；若尚未完成部署初始化則拋出 404。"""
        if session is not None:
            clinic = await self._clinic_repository.get_default_clinic(session)
        else:
            async with self._uow.read_session() as read_session:
                clinic = await self._clinic_repository.get_default_clinic(read_session)

        if clinic is None:
            raise BusinessException(
                code=ErrorCode.RESOURCE_NOT_FOUND,
                message_key="errors.common.notFound",
                status_code=404,
            )
        return _to_summary_dto(clinic)

    async def get_by_id(
        self,
        clinic_id: UUID,
        *,
        session: AsyncSession | None = None,
    ) -> ClinicSummaryDto | None:
        """依診所主鍵唯讀查詢摘要。"""
        if session is not None:
            clinic = await self._clinic_repository.get_by_id(session, clinic_id)
        else:
            async with self._uow.read_session() as read_session:
                clinic = await self._clinic_repository.get_by_id(read_session, clinic_id)

        if clinic is None:
            return None
        return _to_summary_dto(clinic)
