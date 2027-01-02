from typing import Annotated, cast

from fastapi import Depends, Request

from medhub_api.common.db.unit_of_work import UnitOfWork
from medhub_api.modules.audit.dependencies import get_write_audit_log_use_case
from medhub_api.modules.audit.use_cases.commands.write_audit_log_use_case import (
    WriteAuditLogUseCase,
)
from medhub_api.modules.schedule.ports.session_registration_lifecycle_port import (
    NoOpSessionRegistrationLifecyclePort,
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
from medhub_api.modules.schedule.services.queries.schedule_query_service import (
    ScheduleQueryService,
)
from medhub_api.modules.schedule.use_cases.commands.finalize_suspending_session_use_case import (
    FinalizeSuspendingSessionUseCase,
)
from medhub_api.modules.schedule.use_cases.commands.lock_and_allocate_session_sequence_use_case import (
    LockAndAllocateSessionSequenceUseCase,
)
from medhub_api.modules.staff.dependencies import get_staff_query_service
from medhub_api.modules.staff.services.queries.staff_query_service import StaffQueryService


def _get_uow(request: Request) -> UnitOfWork:
    return cast(UnitOfWork, request.app.state.uow)


def get_registration_lifecycle_port(request: Request) -> SessionRegistrationLifecyclePort:
    """從 app.state 取得排班反向掛號連動 Port（避開測試清除 dependency_overrides 誤傷，缺省回退 NoOp，對齊 02_03/D-01）。"""
    port = getattr(request.app.state, "session_registration_lifecycle_port", None)
    if port is None:
        return NoOpSessionRegistrationLifecyclePort()
    return cast(SessionRegistrationLifecyclePort, port)


def get_clinic_room_repository() -> ClinicRoomRepository:
    """組裝 ClinicRoomRepository（零跨模組依賴）。"""
    return ClinicRoomRepository()


def get_shift_template_repository() -> ShiftTemplateRepository:
    """組裝 ShiftTemplateRepository（零跨模組依賴）。"""
    return ShiftTemplateRepository()


def get_weekly_schedule_template_repository() -> WeeklyScheduleTemplateRepository:
    """組裝 WeeklyScheduleTemplateRepository（零跨模組依賴）。"""
    return WeeklyScheduleTemplateRepository()


def get_clinic_session_repository() -> ClinicSessionRepository:
    """組裝 ClinicSessionRepository（零跨模組依賴）。"""
    return ClinicSessionRepository()


def get_schedule_query_service(
    uow: Annotated[UnitOfWork, Depends(_get_uow)],
    room_repository: Annotated[ClinicRoomRepository, Depends(get_clinic_room_repository)],
    shift_template_repository: Annotated[
        ShiftTemplateRepository, Depends(get_shift_template_repository)
    ],
    weekly_template_repository: Annotated[
        WeeklyScheduleTemplateRepository, Depends(get_weekly_schedule_template_repository)
    ],
    session_repository: Annotated[ClinicSessionRepository, Depends(get_clinic_session_repository)],
) -> ScheduleQueryService:
    """組裝 ScheduleQueryService（零跨模組依賴，供本模組與 02_03/02_04/04/06 安全匯入）。"""
    return ScheduleQueryService(
        uow=uow,
        room_repository=room_repository,
        shift_template_repository=shift_template_repository,
        weekly_template_repository=weekly_template_repository,
        session_repository=session_repository,
    )


def get_schedule_command_service_for_use_cases(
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
    """供跨模組專用 UseCase 組裝內部 ScheduleCommandService。"""
    return ScheduleCommandService(
        room_repository=room_repository,
        shift_template_repository=shift_template_repository,
        weekly_template_repository=weekly_template_repository,
        session_repository=session_repository,
        staff_query_service=staff_query_service,
    )


def get_lock_and_allocate_session_sequence_use_case(
    schedule_command_service: Annotated[
        ScheduleCommandService, Depends(get_schedule_command_service_for_use_cases)
    ],
) -> LockAndAllocateSessionSequenceUseCase:
    """組裝跨 Boundary 診次升冪鎖定與原子發號 UseCase（對齊 02_03/D-01、D-07）。"""
    return LockAndAllocateSessionSequenceUseCase(schedule_command_service=schedule_command_service)


def get_finalize_suspending_session_use_case(
    uow: Annotated[UnitOfWork, Depends(_get_uow)],
    schedule_command_service: Annotated[
        ScheduleCommandService, Depends(get_schedule_command_service_for_use_cases)
    ],
    write_audit_log_use_case: Annotated[
        WriteAuditLogUseCase, Depends(get_write_audit_log_use_case)
    ],
    registration_lifecycle_port: Annotated[
        SessionRegistrationLifecyclePort, Depends(get_registration_lifecycle_port)
    ],
) -> FinalizeSuspendingSessionUseCase:
    """組裝停診收尾看診中歸零自動收口 UseCase（對齊 02_03/D-03）。"""
    return FinalizeSuspendingSessionUseCase(
        uow=uow,
        schedule_command_service=schedule_command_service,
        write_audit_log_use_case=write_audit_log_use_case,
        registration_lifecycle_port=registration_lifecycle_port,
    )
