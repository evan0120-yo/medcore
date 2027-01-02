from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from medhub_api.modules.schedule.use_cases.commands.finalize_suspending_session_use_case import (
    FinalizeSuspendingSessionUseCase,
)


class FinalizeSuspendingSessionIfDrainedUseCase:
    """掛號端觸發停診收尾自動歸零收口 UseCase（跨 Boundary 委派給 schedule.FinalizeSuspendingSessionUseCase，對齊 02_03/D-03）。

    職責：
    - 預留供 `02_04`／PRD `03` 醫師完成看診（`IN_CONSULTATION → COMPLETED`）或離開看診狀態當下，
      於同交易（或獨立交易）呼叫本 UseCase，若所屬診次處於 `SUSPENDING` 且已無其他 `IN_CONSULTATION`
      病患，立即自動推進為 `SUSPENDED` 並釋放實體診間 PG Partial 排他鎖。
    """

    def __init__(
        self,
        finalize_suspending_session_use_case: FinalizeSuspendingSessionUseCase,
    ) -> None:
        self._finalize_suspending_session_use_case = finalize_suspending_session_use_case

    async def execute(
        self,
        *,
        clinic_id: UUID,
        session_id: UUID,
        actor_user_id: UUID | None = None,
        actor_name_snapshot: str = "系統自動收口",
        existing_session: AsyncSession | None = None,
    ) -> bool:
        # 1. 跨 Boundary 委派 schedule.FinalizeSuspendingSessionUseCase 檢核 IN_CONSULTATION 歸零並推進 SUSPENDED
        return await self._finalize_suspending_session_use_case.execute(
            clinic_id=clinic_id,
            session_id=session_id,
            actor_user_id=actor_user_id,
            actor_name_snapshot=actor_name_snapshot,
            existing_session=existing_session,
        )
