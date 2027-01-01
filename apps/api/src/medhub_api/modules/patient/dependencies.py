from typing import Annotated, cast

from fastapi import Depends, Request

from medhub_api.common.db.unit_of_work import UnitOfWork
from medhub_api.modules.patient.repositories.clinic_chart_sequence_repository import (
    ClinicChartSequenceRepository,
)
from medhub_api.modules.patient.repositories.patient_allergy_repository import (
    PatientAllergyRepository,
)
from medhub_api.modules.patient.repositories.patient_clinical_background_repository import (
    PatientClinicalBackgroundRepository,
)
from medhub_api.modules.patient.repositories.patient_repository import PatientRepository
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


def _get_uow(request: Request) -> UnitOfWork:
    return cast(UnitOfWork, request.app.state.uow)


def get_clinic_chart_sequence_repository() -> ClinicChartSequenceRepository:
    """組裝 ClinicChartSequenceRepository（零跨模組依賴）。"""
    return ClinicChartSequenceRepository()


def get_patient_repository() -> PatientRepository:
    """組裝 PatientRepository（零跨模組依賴）。"""
    return PatientRepository()


def get_patient_clinical_background_repository() -> PatientClinicalBackgroundRepository:
    """組裝 PatientClinicalBackgroundRepository（零跨模組依賴）。"""
    return PatientClinicalBackgroundRepository()


def get_patient_allergy_repository() -> PatientAllergyRepository:
    """組裝 PatientAllergyRepository（零跨模組依賴）。"""
    return PatientAllergyRepository()


def get_patient_query_service(
    uow: Annotated[UnitOfWork, Depends(_get_uow)],
    patient_repository: Annotated[PatientRepository, Depends(get_patient_repository)],
    clinical_background_repository: Annotated[
        PatientClinicalBackgroundRepository,
        Depends(get_patient_clinical_background_repository),
    ],
    allergy_repository: Annotated[
        PatientAllergyRepository, Depends(get_patient_allergy_repository)
    ],
) -> PatientQueryService:
    """組裝 PatientQueryService（零跨模組依賴，供本模組與未來掛號／看診／醫囑／藥局／FHIR 安全匯入）。"""
    return PatientQueryService(
        uow=uow,
        patient_repository=patient_repository,
        clinical_background_repository=clinical_background_repository,
        allergy_repository=allergy_repository,
    )


def get_patient_command_service(
    patient_repository: Annotated[PatientRepository, Depends(get_patient_repository)],
    chart_sequence_repository: Annotated[
        ClinicChartSequenceRepository,
        Depends(get_clinic_chart_sequence_repository),
    ],
) -> PatientCommandService:
    """組裝 PatientCommandService（僅供本模組 CommandUseCase 依賴）。"""
    return PatientCommandService(
        patient_repository=patient_repository,
        chart_sequence_repository=chart_sequence_repository,
    )


def get_patient_clinical_background_command_service(
    patient_repository: Annotated[PatientRepository, Depends(get_patient_repository)],
    clinical_background_repository: Annotated[
        PatientClinicalBackgroundRepository,
        Depends(get_patient_clinical_background_repository),
    ],
) -> PatientClinicalBackgroundCommandService:
    """組裝 PatientClinicalBackgroundCommandService（僅供本模組 CommandUseCase 依賴）。"""
    return PatientClinicalBackgroundCommandService(
        patient_repository=patient_repository,
        clinical_background_repository=clinical_background_repository,
    )


def get_patient_allergy_command_service(
    patient_repository: Annotated[PatientRepository, Depends(get_patient_repository)],
    allergy_repository: Annotated[
        PatientAllergyRepository, Depends(get_patient_allergy_repository)
    ],
) -> PatientAllergyCommandService:
    """組裝 PatientAllergyCommandService（僅供本模組 CommandUseCase 依賴）。"""
    return PatientAllergyCommandService(
        patient_repository=patient_repository,
        allergy_repository=allergy_repository,
    )
