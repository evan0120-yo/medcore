from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from medhub_api.modules.registration.services.commands.registration_command_service import (
    RegistrationCommandService,
)


class SuspendSessionRegistrationsUseCase:
    """診次停診同交易掛號處置 UseCase（由 SessionRegistrationLifecyclePort 實作委派呼叫，對齊 02_03/D-01、D-04）。"""

    def __init__(self, registration_command_service: RegistrationCommandService) -> None:
        self._registration_command_service = registration_command_service

    async def execute(
        self,
        session: AsyncSession,
        *,
        clinic_id: UUID,
        session_id: UUID,
    ) -> int:
        # 1. 同交易透過 SessionSuspensionDispositionPolicy 將本診次未進診間者批次轉為 SUSPENDED_PENDING_RESCHEDULE
        return await self._registration_command_service.suspend_session_registrations(
            session,
            clinic_id=clinic_id,
            session_id=session_id,
        )
