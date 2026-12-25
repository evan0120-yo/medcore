from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from medhub_api.modules.clinic.dto.clinic_summary_dto import ClinicSummaryDto
from medhub_api.modules.clinic.services.commands.clinic_command_service import ClinicCommandService


class LockClinicUseCase:
    """跨 Boundary 共用排他行鎖 UseCase：執行 SELECT clinics FOR UPDATE 序列化保護 E1/E3/E4/E5（對齊 D-03、D-06）。"""

    def __init__(self, clinic_command_service: ClinicCommandService) -> None:
        self._clinic_command_service = clinic_command_service

    async def execute(self, clinic_id: UUID, *, existing_session: AsyncSession) -> ClinicSummaryDto:
        # 1. 於呼叫方交易首句對指定診所主檔加排他行鎖並回傳最新已提交快照
        return await self._clinic_command_service.lock_clinic_for_update(
            existing_session, clinic_id
        )
