from typing import Annotated, cast

from fastapi import Depends, Request

from medhub_api.common.db.unit_of_work import UnitOfWork
from medhub_api.modules.audit.dependencies import get_write_audit_log_use_case
from medhub_api.modules.audit.use_cases.commands.write_audit_log_use_case import (
    WriteAuditLogUseCase,
)
from medhub_api.modules.clinic.dependencies import (
    get_clinic_command_service,
    get_clinic_query_service,
    get_lock_clinic_use_case,
)
from medhub_api.modules.clinic.services.commands.clinic_command_service import ClinicCommandService
from medhub_api.modules.clinic.services.queries.clinic_query_service import ClinicQueryService
from medhub_api.modules.clinic.use_cases.commands.lock_clinic_use_case import LockClinicUseCase
from medhub_api.modules.clinic.use_cases.commands.update_clinic_field_settings_use_case import (
    UpdateClinicFieldSettingsUseCase,
)
from medhub_api.modules.clinic.use_cases.commands.update_clinic_policies_use_case import (
    UpdateClinicPoliciesUseCase,
)
from medhub_api.modules.clinic.use_cases.commands.update_clinic_profile_use_case import (
    UpdateClinicProfileUseCase,
)
from medhub_api.modules.clinic.use_cases.queries.get_clinic_field_settings_query_use_case import (
    GetClinicFieldSettingsQueryUseCase,
)
from medhub_api.modules.clinic.use_cases.queries.get_clinic_policies_query_use_case import (
    GetClinicPoliciesQueryUseCase,
)
from medhub_api.modules.clinic.use_cases.queries.get_clinic_profile_query_use_case import (
    GetClinicProfileQueryUseCase,
)
from medhub_api.modules.staff.dependencies import get_staff_query_service
from medhub_api.modules.staff.services.queries.staff_query_service import StaffQueryService


def _get_uow(request: Request) -> UnitOfWork:
    return cast(UnitOfWork, request.app.state.uow)


def get_clinic_profile_query_use_case(
    clinic_query_service: Annotated[ClinicQueryService, Depends(get_clinic_query_service)],
) -> GetClinicProfileQueryUseCase:
    return GetClinicProfileQueryUseCase(clinic_query_service=clinic_query_service)


def get_update_clinic_profile_use_case(
    uow: Annotated[UnitOfWork, Depends(_get_uow)],
    clinic_command_service: Annotated[ClinicCommandService, Depends(get_clinic_command_service)],
    write_audit_log_use_case: Annotated[
        WriteAuditLogUseCase, Depends(get_write_audit_log_use_case)
    ],
) -> UpdateClinicProfileUseCase:
    return UpdateClinicProfileUseCase(
        uow=uow,
        clinic_command_service=clinic_command_service,
        write_audit_log_use_case=write_audit_log_use_case,
    )


def get_clinic_field_settings_query_use_case(
    clinic_query_service: Annotated[ClinicQueryService, Depends(get_clinic_query_service)],
) -> GetClinicFieldSettingsQueryUseCase:
    return GetClinicFieldSettingsQueryUseCase(clinic_query_service=clinic_query_service)


def get_update_clinic_field_settings_use_case(
    uow: Annotated[UnitOfWork, Depends(_get_uow)],
    clinic_command_service: Annotated[ClinicCommandService, Depends(get_clinic_command_service)],
    write_audit_log_use_case: Annotated[
        WriteAuditLogUseCase, Depends(get_write_audit_log_use_case)
    ],
) -> UpdateClinicFieldSettingsUseCase:
    return UpdateClinicFieldSettingsUseCase(
        uow=uow,
        clinic_command_service=clinic_command_service,
        write_audit_log_use_case=write_audit_log_use_case,
    )


def get_clinic_policies_query_use_case(
    uow: Annotated[UnitOfWork, Depends(_get_uow)],
    clinic_query_service: Annotated[ClinicQueryService, Depends(get_clinic_query_service)],
    staff_query_service: Annotated[StaffQueryService, Depends(get_staff_query_service)],
) -> GetClinicPoliciesQueryUseCase:
    return GetClinicPoliciesQueryUseCase(
        uow=uow,
        clinic_query_service=clinic_query_service,
        staff_query_service=staff_query_service,
    )


def get_update_clinic_policies_use_case(
    uow: Annotated[UnitOfWork, Depends(_get_uow)],
    lock_clinic_use_case: Annotated[LockClinicUseCase, Depends(get_lock_clinic_use_case)],
    clinic_command_service: Annotated[ClinicCommandService, Depends(get_clinic_command_service)],
    staff_query_service: Annotated[StaffQueryService, Depends(get_staff_query_service)],
    write_audit_log_use_case: Annotated[
        WriteAuditLogUseCase, Depends(get_write_audit_log_use_case)
    ],
) -> UpdateClinicPoliciesUseCase:
    return UpdateClinicPoliciesUseCase(
        uow=uow,
        lock_clinic_use_case=lock_clinic_use_case,
        clinic_command_service=clinic_command_service,
        staff_query_service=staff_query_service,
        write_audit_log_use_case=write_audit_log_use_case,
    )
