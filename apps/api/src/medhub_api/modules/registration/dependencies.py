from typing import Annotated, cast

from fastapi import Depends, Request

from medhub_api.common.db.unit_of_work import UnitOfWork
from medhub_api.modules.patient.dependencies import get_patient_query_service
from medhub_api.modules.patient.services.queries.patient_query_service import PatientQueryService
from medhub_api.modules.registration.repositories.registration_repository import (
    RegistrationRepository,
)
from medhub_api.modules.registration.repositories.registration_reschedule_log_repository import (
    RegistrationRescheduleLogRepository,
)
from medhub_api.modules.registration.services.policies.visit_type_classifier_policy import (
    ClinicWideCompletedVisitPolicy,
)
from medhub_api.modules.registration.services.queries.registration_query_service import (
    RegistrationQueryService,
)
from medhub_api.modules.schedule.dependencies import get_schedule_query_service
from medhub_api.modules.schedule.services.queries.schedule_query_service import (
    ScheduleQueryService,
)


def _get_uow(request: Request) -> UnitOfWork:
    return cast(UnitOfWork, request.app.state.uow)


def get_registration_repository() -> RegistrationRepository:
    """組裝 RegistrationRepository（零反向依賴）。"""
    return RegistrationRepository()


def get_registration_reschedule_log_repository() -> RegistrationRescheduleLogRepository:
    """組裝 RegistrationRescheduleLogRepository（零反向依賴）。"""
    return RegistrationRescheduleLogRepository()


def get_registration_query_service(
    uow: Annotated[UnitOfWork, Depends(_get_uow)],
    registration_repository: Annotated[
        RegistrationRepository, Depends(get_registration_repository)
    ],
    reschedule_log_repository: Annotated[
        RegistrationRescheduleLogRepository,
        Depends(get_registration_reschedule_log_repository),
    ],
    schedule_query_service: Annotated[ScheduleQueryService, Depends(get_schedule_query_service)],
    patient_query_service: Annotated[PatientQueryService, Depends(get_patient_query_service)],
) -> RegistrationQueryService:
    """組裝 RegistrationQueryService（供本模組與未來 02_04 候診／03 看診／06 FHIR 跨 Boundary 唯讀依賴）。"""
    return RegistrationQueryService(
        uow=uow,
        registration_repository=registration_repository,
        reschedule_log_repository=reschedule_log_repository,
        schedule_query_service=schedule_query_service,
        patient_query_service=patient_query_service,
        visit_type_policy=ClinicWideCompletedVisitPolicy(registration_repository),
    )
