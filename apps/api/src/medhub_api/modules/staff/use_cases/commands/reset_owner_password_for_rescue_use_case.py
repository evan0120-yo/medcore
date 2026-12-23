from sqlalchemy.ext.asyncio import AsyncSession

from medhub_api.common.db.unit_of_work import UnitOfWork
from medhub_api.modules.staff.dto.staff_dto import (
    ClinicOwnerSummaryDto,
    ResetOwnerPasswordForRescueCommand,
)
from medhub_api.modules.staff.services.commands.staff_command_service import StaffCommandService


class ResetOwnerPasswordForRescueUseCase:
    """E6 緊急救援：重設目標有效診所負責人之臨時密碼並寫入 24h 救援截止時間。"""

    def __init__(
        self,
        uow: UnitOfWork,
        staff_command_service: StaffCommandService,
    ) -> None:
        self._uow = uow
        self._staff_command_service = staff_command_service

    async def execute(
        self,
        command: ResetOwnerPasswordForRescueCommand,
        *,
        existing_session: AsyncSession | None = None,
    ) -> ClinicOwnerSummaryDto:
        # 1. 於交易邊界內核驗目標為有效 CLINIC_OWNER 並更新密碼雜湊、must_change_password 與救援到期時間
        async with self._uow.transaction(
            clinic_id=command.clinic_id,
            existing_session=existing_session,
        ) as session:
            return await self._staff_command_service.reset_owner_password_for_rescue(
                session, command
            )
