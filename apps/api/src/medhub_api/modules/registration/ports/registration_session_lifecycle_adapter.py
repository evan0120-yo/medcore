from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from medhub_api.modules.registration.repositories.registration_repository import (
    RegistrationRepository,
)
from medhub_api.modules.registration.repositories.registration_reschedule_log_repository import (
    RegistrationRescheduleLogRepository,
)
from medhub_api.modules.registration.services.commands.registration_command_service import (
    RegistrationCommandService,
)
from medhub_api.modules.registration.services.policies.session_suspension_disposition_policy import (
    SuspendToPendingReschedulePolicy,
)
from medhub_api.modules.registration.services.queries.registration_query_service import (
    RegistrationQueryService,
)
from medhub_api.modules.registration.use_cases.commands.suspend_session_registrations_use_case import (
    SuspendSessionRegistrationsUseCase,
)
from medhub_api.modules.schedule.ports.session_registration_lifecycle_port import (
    SessionRegistrationCounts,
    SessionSuspensionDispositionResult,
)


class RegistrationSessionLifecyclePortAdapter:
    """實作 schedule.ports.SessionRegistrationLifecyclePort（由 main.py 注入至 app.state，維持零循環 DAG，對齊 02_03/D-01）。"""

    def __init__(
        self,
        *,
        registration_query_service: RegistrationQueryService,
        suspend_session_registrations_use_case: SuspendSessionRegistrationsUseCase,
    ) -> None:
        self._registration_query_service = registration_query_service
        self._suspend_session_registrations_use_case = suspend_session_registrations_use_case

    async def get_session_registration_counts(
        self,
        session: AsyncSession,
        *,
        clinic_id: UUID,
        session_id: UUID,
    ) -> SessionRegistrationCounts:
        return await self._registration_query_service.get_session_lifecycle_counts(
            session,
            clinic_id=clinic_id,
            session_id=session_id,
        )

    async def apply_session_suspension_disposition(
        self,
        session: AsyncSession,
        *,
        clinic_id: UUID,
        session_id: UUID,
    ) -> SessionSuspensionDispositionResult:
        affected_count = await self._suspend_session_registrations_use_case.execute(
            session,
            clinic_id=clinic_id,
            session_id=session_id,
        )
        return SessionSuspensionDispositionResult(affected_registration_count=affected_count)


def create_registration_session_lifecycle_port(
    *,
    registration_repository: RegistrationRepository | None = None,
    reschedule_log_repository: RegistrationRescheduleLogRepository | None = None,
) -> RegistrationSessionLifecyclePortAdapter:
    """建構注入至 app.state 之 Port 實作（支援測試傳入 InMemoryRepository）。"""
    resolved_reg_repo = registration_repository or RegistrationRepository()
    resolved_log_repo = reschedule_log_repository or RegistrationRescheduleLogRepository()
    query_service = RegistrationQueryService(
        uow=None,
        registration_repository=resolved_reg_repo,
        reschedule_log_repository=resolved_log_repo,
    )
    command_service = RegistrationCommandService(
        registration_repository=resolved_reg_repo,
        reschedule_log_repository=resolved_log_repo,
        suspension_disposition_policy=SuspendToPendingReschedulePolicy(),
    )
    suspend_use_case = SuspendSessionRegistrationsUseCase(
        registration_command_service=command_service
    )
    return RegistrationSessionLifecyclePortAdapter(
        registration_query_service=query_service,
        suspend_session_registrations_use_case=suspend_use_case,
    )
