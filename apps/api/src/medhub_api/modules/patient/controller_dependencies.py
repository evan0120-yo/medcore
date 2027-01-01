from typing import Annotated, cast

from fastapi import Depends, Request

from medhub_api.common.db.unit_of_work import UnitOfWork
from medhub_api.modules.audit.dependencies import get_write_audit_log_use_case
from medhub_api.modules.audit.use_cases.commands.write_audit_log_use_case import (
    WriteAuditLogUseCase,
)
from medhub_api.modules.clinic.dependencies import get_clinic_query_service
from medhub_api.modules.clinic.services.queries.clinic_query_service import ClinicQueryService
from medhub_api.modules.patient.dependencies import (
    get_patient_allergy_command_service,
    get_patient_clinical_background_command_service,
    get_patient_command_service,
    get_patient_query_service,
)
from medhub_api.modules.patient.services.commands.patient_allergy_command_service import (
    PatientAllergyCommandService,
)
from medhub_api.modules.patient.services.commands.patient_clinical_background_command_service import (
    PatientClinicalBackgroundCommandService,
)
from medhub_api.modules.patient.services.commands.patient_command_service import (
    PatientCommandService,
)
from medhub_api.modules.patient.services.queries.patient_query_service import PatientQueryService
from medhub_api.modules.patient.use_cases.commands.create_patient_use_case import (
    CreatePatientUseCase,
)
from medhub_api.modules.patient.use_cases.commands.update_patient_allergies_use_case import (
    UpdatePatientAllergiesUseCase,
)
from medhub_api.modules.patient.use_cases.commands.update_patient_clinical_background_use_case import (
    UpdatePatientClinicalBackgroundUseCase,
)
from medhub_api.modules.patient.use_cases.commands.update_patient_use_case import (
    UpdatePatientUseCase,
)
from medhub_api.modules.patient.use_cases.queries.get_patient_allergies_query_use_case import (
    GetPatientAllergiesQueryUseCase,
)
from medhub_api.modules.patient.use_cases.queries.get_patient_clinical_background_query_use_case import (
    GetPatientClinicalBackgroundQueryUseCase,
)
from medhub_api.modules.patient.use_cases.queries.get_patient_detail_query_use_case import (
    GetPatientDetailQueryUseCase,
)
from medhub_api.modules.patient.use_cases.queries.list_patients_query_use_case import (
    ListPatientsQueryUseCase,
)


def _get_uow(request: Request) -> UnitOfWork:
    return cast(UnitOfWork, request.app.state.uow)


def get_list_patients_query_use_case(
    patient_query_service: Annotated[PatientQueryService, Depends(get_patient_query_service)],
) -> ListPatientsQueryUseCase:
    return ListPatientsQueryUseCase(patient_query_service=patient_query_service)


def get_patient_detail_query_use_case(
    uow: Annotated[UnitOfWork, Depends(_get_uow)],
    patient_query_service: Annotated[PatientQueryService, Depends(get_patient_query_service)],
    clinic_query_service: Annotated[ClinicQueryService, Depends(get_clinic_query_service)],
) -> GetPatientDetailQueryUseCase:
    return GetPatientDetailQueryUseCase(
        uow=uow,
        patient_query_service=patient_query_service,
        clinic_query_service=clinic_query_service,
    )


def get_create_patient_use_case(
    uow: Annotated[UnitOfWork, Depends(_get_uow)],
    clinic_query_service: Annotated[ClinicQueryService, Depends(get_clinic_query_service)],
    patient_command_service: Annotated[PatientCommandService, Depends(get_patient_command_service)],
    write_audit_log_use_case: Annotated[
        WriteAuditLogUseCase, Depends(get_write_audit_log_use_case)
    ],
) -> CreatePatientUseCase:
    return CreatePatientUseCase(
        uow=uow,
        clinic_query_service=clinic_query_service,
        patient_command_service=patient_command_service,
        write_audit_log_use_case=write_audit_log_use_case,
    )


def get_update_patient_use_case(
    uow: Annotated[UnitOfWork, Depends(_get_uow)],
    clinic_query_service: Annotated[ClinicQueryService, Depends(get_clinic_query_service)],
    patient_command_service: Annotated[PatientCommandService, Depends(get_patient_command_service)],
    write_audit_log_use_case: Annotated[
        WriteAuditLogUseCase, Depends(get_write_audit_log_use_case)
    ],
) -> UpdatePatientUseCase:
    return UpdatePatientUseCase(
        uow=uow,
        clinic_query_service=clinic_query_service,
        patient_command_service=patient_command_service,
        write_audit_log_use_case=write_audit_log_use_case,
    )


def get_patient_clinical_background_query_use_case(
    uow: Annotated[UnitOfWork, Depends(_get_uow)],
    patient_query_service: Annotated[PatientQueryService, Depends(get_patient_query_service)],
    clinic_query_service: Annotated[ClinicQueryService, Depends(get_clinic_query_service)],
) -> GetPatientClinicalBackgroundQueryUseCase:
    return GetPatientClinicalBackgroundQueryUseCase(
        uow=uow,
        patient_query_service=patient_query_service,
        clinic_query_service=clinic_query_service,
    )


def get_update_patient_clinical_background_use_case(
    uow: Annotated[UnitOfWork, Depends(_get_uow)],
    clinic_query_service: Annotated[ClinicQueryService, Depends(get_clinic_query_service)],
    clinical_background_command_service: Annotated[
        PatientClinicalBackgroundCommandService,
        Depends(get_patient_clinical_background_command_service),
    ],
    write_audit_log_use_case: Annotated[
        WriteAuditLogUseCase, Depends(get_write_audit_log_use_case)
    ],
) -> UpdatePatientClinicalBackgroundUseCase:
    return UpdatePatientClinicalBackgroundUseCase(
        uow=uow,
        clinic_query_service=clinic_query_service,
        clinical_background_command_service=clinical_background_command_service,
        write_audit_log_use_case=write_audit_log_use_case,
    )


def get_patient_allergies_query_use_case(
    patient_query_service: Annotated[PatientQueryService, Depends(get_patient_query_service)],
) -> GetPatientAllergiesQueryUseCase:
    return GetPatientAllergiesQueryUseCase(patient_query_service=patient_query_service)


def get_update_patient_allergies_use_case(
    uow: Annotated[UnitOfWork, Depends(_get_uow)],
    allergy_command_service: Annotated[
        PatientAllergyCommandService,
        Depends(get_patient_allergy_command_service),
    ],
    write_audit_log_use_case: Annotated[
        WriteAuditLogUseCase, Depends(get_write_audit_log_use_case)
    ],
) -> UpdatePatientAllergiesUseCase:
    return UpdatePatientAllergiesUseCase(
        uow=uow,
        allergy_command_service=allergy_command_service,
        write_audit_log_use_case=write_audit_log_use_case,
    )
