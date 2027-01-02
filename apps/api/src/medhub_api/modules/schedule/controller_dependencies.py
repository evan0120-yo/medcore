from typing import Annotated, cast

from fastapi import Depends, Request

from medhub_api.common.db.unit_of_work import UnitOfWork
from medhub_api.modules.audit.dependencies import get_write_audit_log_use_case
from medhub_api.modules.audit.use_cases.commands.write_audit_log_use_case import (
    WriteAuditLogUseCase,
)
from medhub_api.modules.clinic.dependencies import get_lock_clinic_use_case
from medhub_api.modules.clinic.use_cases.commands.lock_clinic_use_case import LockClinicUseCase
from medhub_api.modules.schedule.dependencies import (
    get_clinic_room_repository,
    get_clinic_session_repository,
    get_registration_lifecycle_port,
    get_schedule_query_service,
    get_shift_template_repository,
    get_weekly_schedule_template_repository,
)
from medhub_api.modules.schedule.ports.session_registration_lifecycle_port import (
    SessionRegistrationLifecyclePort,
)
from medhub_api.modules.schedule.repositories.clinic_room_repository import ClinicRoomRepository
from medhub_api.modules.schedule.repositories.clinic_session_repository import (
    ClinicSessionRepository,
)
from medhub_api.modules.schedule.repositories.shift_template_repository import (
    ShiftTemplateRepository,
)
from medhub_api.modules.schedule.repositories.weekly_schedule_template_repository import (
    WeeklyScheduleTemplateRepository,
)
from medhub_api.modules.schedule.services.commands.schedule_command_service import (
    ScheduleCommandService,
)
from medhub_api.modules.schedule.services.policies.session_suspend_policy import (
    GracefulDrainSuspendPolicy,
)
from medhub_api.modules.schedule.services.queries.schedule_query_service import (
    ScheduleQueryService,
)
from medhub_api.modules.schedule.use_cases.commands.apply_weekly_templates_use_case import (
    ApplyWeeklyTemplatesUseCase,
)
from medhub_api.modules.schedule.use_cases.commands.create_room_use_case import CreateRoomUseCase
from medhub_api.modules.schedule.use_cases.commands.create_session_use_case import (
    CreateSessionUseCase,
)
from medhub_api.modules.schedule.use_cases.commands.create_shift_template_use_case import (
    CreateShiftTemplateUseCase,
)
from medhub_api.modules.schedule.use_cases.commands.create_weekly_template_use_case import (
    CreateWeeklyTemplateUseCase,
)
from medhub_api.modules.schedule.use_cases.commands.delete_weekly_template_use_case import (
    DeleteWeeklyTemplateUseCase,
)
from medhub_api.modules.schedule.use_cases.commands.substitute_session_practitioner_use_case import (
    SubstituteSessionPractitionerUseCase,
)
from medhub_api.modules.schedule.use_cases.commands.suspend_session_use_case import (
    SuspendSessionUseCase,
)
from medhub_api.modules.schedule.use_cases.commands.update_room_use_case import UpdateRoomUseCase
from medhub_api.modules.schedule.use_cases.commands.update_session_use_case import (
    UpdateSessionUseCase,
)
from medhub_api.modules.schedule.use_cases.commands.update_shift_overlap_priorities_use_case import (
    UpdateShiftOverlapPrioritiesUseCase,
)
from medhub_api.modules.schedule.use_cases.commands.update_shift_template_use_case import (
    UpdateShiftTemplateUseCase,
)
from medhub_api.modules.schedule.use_cases.commands.update_weekly_template_use_case import (
    UpdateWeeklyTemplateUseCase,
)
from medhub_api.modules.schedule.use_cases.queries.list_practitioners_use_case import (
    ListPractitionersUseCase,
)
from medhub_api.modules.schedule.use_cases.queries.list_rooms_use_case import ListRoomsUseCase
from medhub_api.modules.schedule.use_cases.queries.list_sessions_use_case import ListSessionsUseCase
from medhub_api.modules.schedule.use_cases.queries.list_shift_templates_use_case import (
    ListShiftTemplatesUseCase,
)
from medhub_api.modules.schedule.use_cases.queries.list_weekly_templates_use_case import (
    ListWeeklyTemplatesUseCase,
)
from medhub_api.modules.staff.dependencies import get_staff_query_service
from medhub_api.modules.staff.services.queries.staff_query_service import StaffQueryService


def _get_uow(request: Request) -> UnitOfWork:
    return cast(UnitOfWork, request.app.state.uow)


def get_schedule_command_service(
    room_repository: Annotated[ClinicRoomRepository, Depends(get_clinic_room_repository)],
    shift_template_repository: Annotated[
        ShiftTemplateRepository, Depends(get_shift_template_repository)
    ],
    weekly_template_repository: Annotated[
        WeeklyScheduleTemplateRepository, Depends(get_weekly_schedule_template_repository)
    ],
    session_repository: Annotated[ClinicSessionRepository, Depends(get_clinic_session_repository)],
    staff_query_service: Annotated[StaffQueryService, Depends(get_staff_query_service)],
) -> ScheduleCommandService:
    """組裝 ScheduleCommandService（僅供 schedule 內部 UseCase 依賴）。"""
    return ScheduleCommandService(
        room_repository=room_repository,
        shift_template_repository=shift_template_repository,
        weekly_template_repository=weekly_template_repository,
        session_repository=session_repository,
        staff_query_service=staff_query_service,
    )


def get_list_rooms_use_case(
    schedule_query_service: Annotated[ScheduleQueryService, Depends(get_schedule_query_service)],
) -> ListRoomsUseCase:
    return ListRoomsUseCase(schedule_query_service=schedule_query_service)


def get_create_room_use_case(
    uow: Annotated[UnitOfWork, Depends(_get_uow)],
    schedule_command_service: Annotated[
        ScheduleCommandService, Depends(get_schedule_command_service)
    ],
    write_audit_log_use_case: Annotated[
        WriteAuditLogUseCase, Depends(get_write_audit_log_use_case)
    ],
) -> CreateRoomUseCase:
    return CreateRoomUseCase(
        uow=uow,
        schedule_command_service=schedule_command_service,
        write_audit_log_use_case=write_audit_log_use_case,
    )


def get_update_room_use_case(
    uow: Annotated[UnitOfWork, Depends(_get_uow)],
    schedule_command_service: Annotated[
        ScheduleCommandService, Depends(get_schedule_command_service)
    ],
    write_audit_log_use_case: Annotated[
        WriteAuditLogUseCase, Depends(get_write_audit_log_use_case)
    ],
) -> UpdateRoomUseCase:
    return UpdateRoomUseCase(
        uow=uow,
        schedule_command_service=schedule_command_service,
        write_audit_log_use_case=write_audit_log_use_case,
    )


def get_list_shift_templates_use_case(
    uow: Annotated[UnitOfWork, Depends(_get_uow)],
    lock_clinic_use_case: Annotated[LockClinicUseCase, Depends(get_lock_clinic_use_case)],
    schedule_query_service: Annotated[ScheduleQueryService, Depends(get_schedule_query_service)],
    schedule_command_service: Annotated[
        ScheduleCommandService, Depends(get_schedule_command_service)
    ],
) -> ListShiftTemplatesUseCase:
    return ListShiftTemplatesUseCase(
        uow=uow,
        lock_clinic_use_case=lock_clinic_use_case,
        schedule_query_service=schedule_query_service,
        schedule_command_service=schedule_command_service,
    )


def get_create_shift_template_use_case(
    uow: Annotated[UnitOfWork, Depends(_get_uow)],
    lock_clinic_use_case: Annotated[LockClinicUseCase, Depends(get_lock_clinic_use_case)],
    schedule_command_service: Annotated[
        ScheduleCommandService, Depends(get_schedule_command_service)
    ],
    write_audit_log_use_case: Annotated[
        WriteAuditLogUseCase, Depends(get_write_audit_log_use_case)
    ],
) -> CreateShiftTemplateUseCase:
    return CreateShiftTemplateUseCase(
        uow=uow,
        lock_clinic_use_case=lock_clinic_use_case,
        schedule_command_service=schedule_command_service,
        write_audit_log_use_case=write_audit_log_use_case,
    )


def get_update_shift_template_use_case(
    uow: Annotated[UnitOfWork, Depends(_get_uow)],
    lock_clinic_use_case: Annotated[LockClinicUseCase, Depends(get_lock_clinic_use_case)],
    schedule_command_service: Annotated[
        ScheduleCommandService, Depends(get_schedule_command_service)
    ],
    write_audit_log_use_case: Annotated[
        WriteAuditLogUseCase, Depends(get_write_audit_log_use_case)
    ],
) -> UpdateShiftTemplateUseCase:
    return UpdateShiftTemplateUseCase(
        uow=uow,
        lock_clinic_use_case=lock_clinic_use_case,
        schedule_command_service=schedule_command_service,
        write_audit_log_use_case=write_audit_log_use_case,
    )


def get_update_shift_overlap_priorities_use_case(
    uow: Annotated[UnitOfWork, Depends(_get_uow)],
    lock_clinic_use_case: Annotated[LockClinicUseCase, Depends(get_lock_clinic_use_case)],
    schedule_command_service: Annotated[
        ScheduleCommandService, Depends(get_schedule_command_service)
    ],
    write_audit_log_use_case: Annotated[
        WriteAuditLogUseCase, Depends(get_write_audit_log_use_case)
    ],
) -> UpdateShiftOverlapPrioritiesUseCase:
    return UpdateShiftOverlapPrioritiesUseCase(
        uow=uow,
        lock_clinic_use_case=lock_clinic_use_case,
        schedule_command_service=schedule_command_service,
        write_audit_log_use_case=write_audit_log_use_case,
    )


def get_list_practitioners_use_case(
    staff_query_service: Annotated[StaffQueryService, Depends(get_staff_query_service)],
) -> ListPractitionersUseCase:
    return ListPractitionersUseCase(staff_query_service=staff_query_service)


def get_list_weekly_templates_use_case(
    uow: Annotated[UnitOfWork, Depends(_get_uow)],
    schedule_query_service: Annotated[ScheduleQueryService, Depends(get_schedule_query_service)],
    staff_query_service: Annotated[StaffQueryService, Depends(get_staff_query_service)],
) -> ListWeeklyTemplatesUseCase:
    return ListWeeklyTemplatesUseCase(
        uow=uow,
        schedule_query_service=schedule_query_service,
        staff_query_service=staff_query_service,
    )


def get_create_weekly_template_use_case(
    uow: Annotated[UnitOfWork, Depends(_get_uow)],
    schedule_command_service: Annotated[
        ScheduleCommandService, Depends(get_schedule_command_service)
    ],
    write_audit_log_use_case: Annotated[
        WriteAuditLogUseCase, Depends(get_write_audit_log_use_case)
    ],
) -> CreateWeeklyTemplateUseCase:
    return CreateWeeklyTemplateUseCase(
        uow=uow,
        schedule_command_service=schedule_command_service,
        write_audit_log_use_case=write_audit_log_use_case,
    )


def get_update_weekly_template_use_case(
    uow: Annotated[UnitOfWork, Depends(_get_uow)],
    schedule_command_service: Annotated[
        ScheduleCommandService, Depends(get_schedule_command_service)
    ],
    write_audit_log_use_case: Annotated[
        WriteAuditLogUseCase, Depends(get_write_audit_log_use_case)
    ],
) -> UpdateWeeklyTemplateUseCase:
    return UpdateWeeklyTemplateUseCase(
        uow=uow,
        schedule_command_service=schedule_command_service,
        write_audit_log_use_case=write_audit_log_use_case,
    )


def get_delete_weekly_template_use_case(
    uow: Annotated[UnitOfWork, Depends(_get_uow)],
    schedule_command_service: Annotated[
        ScheduleCommandService, Depends(get_schedule_command_service)
    ],
    write_audit_log_use_case: Annotated[
        WriteAuditLogUseCase, Depends(get_write_audit_log_use_case)
    ],
) -> DeleteWeeklyTemplateUseCase:
    return DeleteWeeklyTemplateUseCase(
        uow=uow,
        schedule_command_service=schedule_command_service,
        write_audit_log_use_case=write_audit_log_use_case,
    )


def get_apply_weekly_templates_use_case(
    uow: Annotated[UnitOfWork, Depends(_get_uow)],
    lock_clinic_use_case: Annotated[LockClinicUseCase, Depends(get_lock_clinic_use_case)],
    schedule_command_service: Annotated[
        ScheduleCommandService, Depends(get_schedule_command_service)
    ],
    write_audit_log_use_case: Annotated[
        WriteAuditLogUseCase, Depends(get_write_audit_log_use_case)
    ],
) -> ApplyWeeklyTemplatesUseCase:
    return ApplyWeeklyTemplatesUseCase(
        uow=uow,
        lock_clinic_use_case=lock_clinic_use_case,
        schedule_command_service=schedule_command_service,
        write_audit_log_use_case=write_audit_log_use_case,
    )


def get_list_sessions_use_case(
    schedule_query_service: Annotated[ScheduleQueryService, Depends(get_schedule_query_service)],
) -> ListSessionsUseCase:
    return ListSessionsUseCase(schedule_query_service=schedule_query_service)


def get_create_session_use_case(
    uow: Annotated[UnitOfWork, Depends(_get_uow)],
    schedule_command_service: Annotated[
        ScheduleCommandService, Depends(get_schedule_command_service)
    ],
    write_audit_log_use_case: Annotated[
        WriteAuditLogUseCase, Depends(get_write_audit_log_use_case)
    ],
) -> CreateSessionUseCase:
    return CreateSessionUseCase(
        uow=uow,
        schedule_command_service=schedule_command_service,
        write_audit_log_use_case=write_audit_log_use_case,
    )


def get_update_session_use_case(
    uow: Annotated[UnitOfWork, Depends(_get_uow)],
    schedule_command_service: Annotated[
        ScheduleCommandService, Depends(get_schedule_command_service)
    ],
    write_audit_log_use_case: Annotated[
        WriteAuditLogUseCase, Depends(get_write_audit_log_use_case)
    ],
) -> UpdateSessionUseCase:
    return UpdateSessionUseCase(
        uow=uow,
        schedule_command_service=schedule_command_service,
        write_audit_log_use_case=write_audit_log_use_case,
    )


def get_substitute_session_practitioner_use_case(
    uow: Annotated[UnitOfWork, Depends(_get_uow)],
    schedule_command_service: Annotated[
        ScheduleCommandService, Depends(get_schedule_command_service)
    ],
    write_audit_log_use_case: Annotated[
        WriteAuditLogUseCase, Depends(get_write_audit_log_use_case)
    ],
    registration_lifecycle_port: Annotated[
        SessionRegistrationLifecyclePort, Depends(get_registration_lifecycle_port)
    ],
) -> SubstituteSessionPractitionerUseCase:
    return SubstituteSessionPractitionerUseCase(
        uow=uow,
        schedule_command_service=schedule_command_service,
        write_audit_log_use_case=write_audit_log_use_case,
        registration_lifecycle_port=registration_lifecycle_port,
    )


def get_suspend_session_use_case(
    uow: Annotated[UnitOfWork, Depends(_get_uow)],
    schedule_command_service: Annotated[
        ScheduleCommandService, Depends(get_schedule_command_service)
    ],
    write_audit_log_use_case: Annotated[
        WriteAuditLogUseCase, Depends(get_write_audit_log_use_case)
    ],
    registration_lifecycle_port: Annotated[
        SessionRegistrationLifecyclePort, Depends(get_registration_lifecycle_port)
    ],
) -> SuspendSessionUseCase:
    return SuspendSessionUseCase(
        uow=uow,
        schedule_command_service=schedule_command_service,
        write_audit_log_use_case=write_audit_log_use_case,
        registration_lifecycle_port=registration_lifecycle_port,
        session_suspend_policy=GracefulDrainSuspendPolicy(),
    )
