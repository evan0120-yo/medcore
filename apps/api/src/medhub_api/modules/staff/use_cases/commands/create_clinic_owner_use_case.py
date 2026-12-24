from sqlalchemy.ext.asyncio import AsyncSession

from medhub_api.common.db.unit_of_work import UnitOfWork
from medhub_api.modules.staff.dto.staff_dto import ClinicOwnerSummaryDto, CreateClinicOwnerCommand
from medhub_api.modules.staff.services.commands.staff_command_service import StaffCommandService


class CreateClinicOwnerUseCase:
    """建立診所負責人帳號與指派 CLINIC_OWNER 角色（供 platform 跨 Boundary 單一交易呼叫）。"""

    def __init__(
        self,
        uow: UnitOfWork,
        staff_command_service: StaffCommandService,
    ) -> None:
        self._uow = uow
        self._staff_command_service = staff_command_service

    async def execute(
        self,
        command: CreateClinicOwnerCommand,
        *,
        existing_session: AsyncSession | None = None,
    ) -> ClinicOwnerSummaryDto:
        # 1. 於交易邊界內驗證 Email 唯一性（含已停用 E10）並建立診所負責人與角色
        async with self._uow.transaction(
            clinic_id=command.clinic_id,
            existing_session=existing_session,
        ) as session:
            return await self._staff_command_service.create_clinic_owner(session, command)
