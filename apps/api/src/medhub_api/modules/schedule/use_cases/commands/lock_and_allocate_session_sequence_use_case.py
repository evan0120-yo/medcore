from collections.abc import Sequence
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from medhub_api.modules.schedule.dto.schedule_dto import ClinicSessionDto
from medhub_api.modules.schedule.services.commands.schedule_command_service import (
    ScheduleCommandService,
)


class LockAndAllocateSessionSequenceUseCase:
    """跨 Boundary 診次升冪排他行鎖與原子發號專用 UseCase（對齊 02_03/D-01、D-07）。

    嚴守架構契約：
    - 外部模組（如 `registration`）僅允許由 `[UseCase]` 層呼叫本 UseCase 完成跨模組寫入，
      絕不於 `Service` 層或直接存取 `schedule.repositories`／`schedule.models`。
    - 雙診次改掛必須呼叫 `lock_sessions_ordered`，於單一交易內依固定 UUID 升冪順序取得
      `SELECT ... FOR UPDATE` 行鎖，徹底杜絕併發 A→B 與 B→A 互轉死鎖。
    """

    def __init__(self, schedule_command_service: ScheduleCommandService) -> None:
        self._schedule_command_service = schedule_command_service

    async def lock_sessions_ordered(
        self,
        session: AsyncSession,
        *,
        clinic_id: UUID,
        session_ids: Sequence[UUID],
    ) -> dict[UUID, ClinicSessionDto]:
        """# 1. 依固定 UUID 升冪順序鎖定單筆或雙診次行並回傳最新快照（任一查無拋 404）。"""
        return await self._schedule_command_service.lock_sessions_ordered(
            session,
            clinic_id=clinic_id,
            session_ids=session_ids,
        )

    async def allocate_next_sequence(
        self,
        session: AsyncSession,
        *,
        clinic_id: UUID,
        session_id: UUID,
    ) -> int:
        """# 2. 於驗證全過後原子遞增指定診次 next_sequence_no += 1 並回傳新流水號序（永不回填，TC-042）。"""
        return await self._schedule_command_service.allocate_next_sequence(
            session,
            clinic_id=clinic_id,
            session_id=session_id,
        )
