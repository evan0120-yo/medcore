from typing import Annotated, cast

from fastapi import Depends, Request

from medhub_api.common.db.unit_of_work import UnitOfWork
from medhub_api.modules.audit.dependencies import get_write_audit_log_use_case
from medhub_api.modules.audit.use_cases.commands.write_audit_log_use_case import (
    WriteAuditLogUseCase,
)
from medhub_api.modules.patient.dependencies import get_patient_query_service
from medhub_api.modules.patient.services.queries.patient_query_service import PatientQueryService
from medhub_api.modules.registration.dependencies import (
    get_registration_query_service,
    get_registration_repository,
    get_registration_reschedule_log_repository,
)
from medhub_api.modules.registration.repositories.registration_repository import (
    RegistrationRepository,
)
from medhub_api.modules.registration.repositories.registration_reschedule_log_repository import (
    RegistrationRescheduleLogRepository,
)
from medhub_api.modules.registration.services.commands.registration_command_service import (
    RegistrationCommandService,
)
from medhub_api.modules.registration.services.policies.reschedule_target_policy import (
    AllowAnyOpenSessionReschedulePolicy,
)
from medhub_api.modules.registration.services.policies.session_suspension_disposition_policy import (
    SuspendToPendingReschedulePolicy,
)
from medhub_api.modules.registration.services.queries.registration_query_service import (
    RegistrationQueryService,
)
from medhub_api.modules.registration.use_cases.commands.cancel_registration_use_case import (
    CancelRegistrationUseCase,
)
from medhub_api.modules.registration.use_cases.commands.create_registration_use_case import (
    CreateRegistrationUseCase,
)
from medhub_api.modules.registration.use_cases.commands.reschedule_registration_use_case import (
    RescheduleRegistrationUseCase,
)
from medhub_api.modules.registration.use_cases.queries.get_registration_detail_query_use_case import (
    GetRegistrationDetailQueryUseCase,
)
from medhub_api.modules.registration.use_cases.queries.list_registration_sessions_query_use_case import (
    ListRegistrationSessionsQueryUseCase,
)
from medhub_api.modules.registration.use_cases.queries.list_registrations_query_use_case import (
    ListRegistrationsQueryUseCase,
)
from medhub_api.modules.schedule.dependencies import (
    get_lock_and_allocate_session_sequence_use_case,
    get_schedule_query_service,
)
from medhub_api.modules.schedule.services.queries.schedule_query_service import (
    ScheduleQueryService,
)
from medhub_api.modules.schedule.use_cases.commands.lock_and_allocate_session_sequence_use_case import (
    LockAndAllocateSessionSequenceUseCase,
)


def _get_uow(request: Request) -> UnitOfWork:
    return cast(UnitOfWork, request.app.state.uow)


def get_registration_command_service(
    registration_repository: Annotated[
        RegistrationRepository, Depends(get_registration_repository)
    ],
    reschedule_log_repository: Annotated[
        RegistrationRescheduleLogRepository,
        Depends(get_registration_reschedule_log_repository),
    ],
) -> RegistrationCommandService:
    """組裝 RegistrationCommandService（僅供 registration 內部 CommandUseCase 依賴）。"""
    return RegistrationCommandService(
        registration_repository=registration_repository,
        reschedule_log_repository=reschedule_log_repository,
        reschedule_target_policy=AllowAnyOpenSessionReschedulePolicy(),
        suspension_disposition_policy=SuspendToPendingReschedulePolicy(),
    )


def get_list_registration_sessions_query_use_case(
    schedule_query_service: Annotated[ScheduleQueryService, Depends(get_schedule_query_service)],
    registration_query_service: Annotated[
        RegistrationQueryService, Depends(get_registration_query_service)
    ],
) -> ListRegistrationSessionsQueryUseCase:
    return ListRegistrationSessionsQueryUseCase(
        schedule_query_service=schedule_query_service,
        registration_query_service=registration_query_service,
    )


def get_list_registrations_query_use_case(
    registration_query_service: Annotated[
        RegistrationQueryService, Depends(get_registration_query_service)
    ],
) -> ListRegistrationsQueryUseCase:
    return ListRegistrationsQueryUseCase(
        registration_query_service=registration_query_service,
    )


def get_get_registration_detail_query_use_case(
    registration_query_service: Annotated[
        RegistrationQueryService, Depends(get_registration_query_service)
    ],
) -> GetRegistrationDetailQueryUseCase:
    return GetRegistrationDetailQueryUseCase(
        registration_query_service=registration_query_service,
    )


def get_create_registration_use_case(
    uow: Annotated[UnitOfWork, Depends(_get_uow)],
    lock_and_allocate_use_case: Annotated[
        LockAndAllocateSessionSequenceUseCase,
        Depends(get_lock_and_allocate_session_sequence_use_case),
    ],
    patient_query_service: Annotated[PatientQueryService, Depends(get_patient_query_service)],
    registration_command_service: Annotated[
        RegistrationCommandService, Depends(get_registration_command_service)
    ],
    registration_query_service: Annotated[
        RegistrationQueryService, Depends(get_registration_query_service)
    ],
    write_audit_log_use_case: Annotated[
        WriteAuditLogUseCase, Depends(get_write_audit_log_use_case)
    ],
) -> CreateRegistrationUseCase:
    return CreateRegistrationUseCase(
        uow=uow,
        lock_and_allocate_use_case=lock_and_allocate_use_case,
        patient_query_service=patient_query_service,
        registration_command_service=registration_command_service,
        registration_query_service=registration_query_service,
        write_audit_log_use_case=write_audit_log_use_case,
    )


def get_reschedule_registration_use_case(
    uow: Annotated[UnitOfWork, Depends(_get_uow)],
    lock_and_allocate_use_case: Annotated[
        LockAndAllocateSessionSequenceUseCase,
        Depends(get_lock_and_allocate_session_sequence_use_case),
    ],
    registration_command_service: Annotated[
        RegistrationCommandService, Depends(get_registration_command_service)
    ],
    registration_query_service: Annotated[
        RegistrationQueryService, Depends(get_registration_query_service)
    ],
    write_audit_log_use_case: Annotated[
        WriteAuditLogUseCase, Depends(get_write_audit_log_use_case)
    ],
) -> RescheduleRegistrationUseCase:
    return RescheduleRegistrationUseCase(
        uow=uow,
        lock_and_allocate_use_case=lock_and_allocate_use_case,
        registration_command_service=registration_command_service,
        registration_query_service=registration_query_service,
        write_audit_log_use_case=write_audit_log_use_case,
    )


def get_cancel_registration_use_case(
    uow: Annotated[UnitOfWork, Depends(_get_uow)],
    registration_command_service: Annotated[
        RegistrationCommandService, Depends(get_registration_command_service)
    ],
    registration_query_service: Annotated[
        RegistrationQueryService, Depends(get_registration_query_service)
    ],
    write_audit_log_use_case: Annotated[
        WriteAuditLogUseCase, Depends(get_write_audit_log_use_case)
    ],
) -> CancelRegistrationUseCase:
    return CancelRegistrationUseCase(
        uow=uow,
        registration_command_service=registration_command_service,
        registration_query_service=registration_query_service,
        write_audit_log_use_case=write_audit_log_use_case,
    )
