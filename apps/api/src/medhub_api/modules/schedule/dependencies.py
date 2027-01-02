from typing import Annotated, cast

from fastapi import Depends, Request

from medhub_api.common.db.unit_of_work import UnitOfWork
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
from medhub_api.modules.schedule.services.queries.schedule_query_service import (
    ScheduleQueryService,
)


def _get_uow(request: Request) -> UnitOfWork:
    return cast(UnitOfWork, request.app.state.uow)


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
    """組裝 ScheduleQueryService（零跨模組依賴，供本模組與未來 02_03/02_04/04/06 安全匯入）。"""
    return ScheduleQueryService(
        uow=uow,
        room_repository=room_repository,
        shift_template_repository=shift_template_repository,
        weekly_template_repository=weekly_template_repository,
        session_repository=session_repository,
    )
