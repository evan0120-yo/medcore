from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query, status

from medhub_api.common.enums.account_scope import AccountScope
from medhub_api.common.security.auth_context import AuthContext
from medhub_api.common.security.permissions import Permission
from medhub_api.modules.auth.guards import require_permissions
from medhub_api.modules.patient.controller_dependencies import (
    get_create_patient_use_case,
    get_list_patients_query_use_case,
    get_patient_allergies_query_use_case,
    get_patient_clinical_background_query_use_case,
    get_patient_detail_query_use_case,
    get_update_patient_allergies_use_case,
    get_update_patient_clinical_background_use_case,
    get_update_patient_use_case,
)
from medhub_api.modules.patient.dto.patient_allergy_dto import (
    PatientAllergyDetailResponseDto,
    UpdatePatientAllergiesRequestDto,
)
from medhub_api.modules.patient.dto.patient_clinical_background_dto import (
    PatientClinicalBackgroundResponseDto,
    UpdatePatientClinicalBackgroundRequestDto,
)
from medhub_api.modules.patient.dto.patient_dto import (
    CreatePatientRequestDto,
    PatientDetailResponseDto,
    PatientListResponseDto,
    UpdatePatientRequestDto,
)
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

# 依《醫療法》第 70 條嚴格不設立任何 DELETE 病人端點（僅提供查詢、建檔、編輯與臨床維護共 8 支 API）
router = APIRouter(prefix="/patients", tags=["patients"])


@router.get(
    "",
    response_model=PatientListResponseDto,
    summary="病人五條件模糊快查與分頁列表",
)
async def list_patients(
    auth_context: Annotated[
        AuthContext,
        Depends(
            require_permissions(
                Permission.PATIENT_READ,
                expected_scope=AccountScope.CLINIC,
            )
        ),
    ],
    use_case: Annotated[ListPatientsQueryUseCase, Depends(get_list_patients_query_use_case)],
    q: Annotated[str | None, Query(max_length=120)] = None,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(alias="pageSize", ge=1, le=100)] = 20,
) -> PatientListResponseDto:
    return await use_case.execute(
        auth_context,
        keyword=q,
        page=page,
        page_size=page_size,
    )


@router.post(
    "",
    response_model=PatientDetailResponseDto,
    status_code=status.HTTP_201_CREATED,
    summary="初診病人建檔（配病歷號、動態欄位與三層防重檔）",
)
async def create_patient(
    payload: CreatePatientRequestDto,
    auth_context: Annotated[
        AuthContext,
        Depends(
            require_permissions(
                Permission.PATIENT_MANAGE,
                expected_scope=AccountScope.CLINIC,
            )
        ),
    ],
    use_case: Annotated[CreatePatientUseCase, Depends(get_create_patient_use_case)],
) -> PatientDetailResponseDto:
    return await use_case.execute(auth_context, payload)


@router.get(
    "/{patient_id}",
    response_model=PatientDetailResponseDto,
    summary="取得單一病人行政詳情與防窺摘要",
)
async def get_patient_detail(
    patient_id: UUID,
    auth_context: Annotated[
        AuthContext,
        Depends(
            require_permissions(
                Permission.PATIENT_READ,
                expected_scope=AccountScope.CLINIC,
            )
        ),
    ],
    use_case: Annotated[GetPatientDetailQueryUseCase, Depends(get_patient_detail_query_use_case)],
) -> PatientDetailResponseDto:
    return await use_case.execute(auth_context, patient_id)


@router.patch(
    "/{patient_id}",
    response_model=PatientDetailResponseDto,
    summary="編輯既有病人行政基本資料（病歷號終身唯讀）",
)
async def update_patient(
    patient_id: UUID,
    payload: UpdatePatientRequestDto,
    auth_context: Annotated[
        AuthContext,
        Depends(
            require_permissions(
                Permission.PATIENT_MANAGE,
                expected_scope=AccountScope.CLINIC,
            )
        ),
    ],
    use_case: Annotated[UpdatePatientUseCase, Depends(get_update_patient_use_case)],
) -> PatientDetailResponseDto:
    return await use_case.execute(auth_context, patient_id, payload)


@router.get(
    "/{patient_id}/clinical-background",
    response_model=PatientClinicalBackgroundResponseDto,
    summary="取得初診健康背景與多筆他院用藥",
)
async def get_patient_clinical_background(
    patient_id: UUID,
    auth_context: Annotated[
        AuthContext,
        Depends(
            require_permissions(
                Permission.CLINICAL_BACKGROUND_EDIT,
                Permission.ENCOUNTER_READ,
                expected_scope=AccountScope.CLINIC,
                require_all=False,
            )
        ),
    ],
    use_case: Annotated[
        GetPatientClinicalBackgroundQueryUseCase,
        Depends(get_patient_clinical_background_query_use_case),
    ],
) -> PatientClinicalBackgroundResponseDto:
    return await use_case.execute(auth_context, patient_id)


@router.put(
    "/{patient_id}/clinical-background",
    response_model=PatientClinicalBackgroundResponseDto,
    summary="更新初診健康背景與維護多筆他院用藥",
)
async def update_patient_clinical_background(
    patient_id: UUID,
    payload: UpdatePatientClinicalBackgroundRequestDto,
    auth_context: Annotated[
        AuthContext,
        Depends(
            require_permissions(
                Permission.CLINICAL_BACKGROUND_EDIT,
                expected_scope=AccountScope.CLINIC,
            )
        ),
    ],
    use_case: Annotated[
        UpdatePatientClinicalBackgroundUseCase,
        Depends(get_update_patient_clinical_background_use_case),
    ],
) -> PatientClinicalBackgroundResponseDto:
    return await use_case.execute(auth_context, patient_id, payload)


@router.get(
    "/{patient_id}/allergies",
    response_model=PatientAllergyDetailResponseDto,
    summary="點擊防窺 ⚠️ 展開過敏史、重大註記與留痕",
)
async def get_patient_allergies(
    patient_id: UUID,
    auth_context: Annotated[
        AuthContext,
        Depends(
            require_permissions(
                Permission.ALLERGY_READ,
                Permission.ALLERGY_EDIT,
                expected_scope=AccountScope.CLINIC,
                require_all=False,
            )
        ),
    ],
    use_case: Annotated[
        GetPatientAllergiesQueryUseCase,
        Depends(get_patient_allergies_query_use_case),
    ],
) -> PatientAllergyDetailResponseDto:
    return await use_case.execute(auth_context, patient_id)


@router.put(
    "/{patient_id}/allergies",
    response_model=PatientAllergyDetailResponseDto,
    summary="直接維護過敏史三態、軟解除過敏項與重大臨床註記",
)
async def update_patient_allergies(
    patient_id: UUID,
    payload: UpdatePatientAllergiesRequestDto,
    auth_context: Annotated[
        AuthContext,
        Depends(
            require_permissions(
                Permission.ALLERGY_EDIT,
                expected_scope=AccountScope.CLINIC,
            )
        ),
    ],
    use_case: Annotated[
        UpdatePatientAllergiesUseCase,
        Depends(get_update_patient_allergies_use_case),
    ],
) -> PatientAllergyDetailResponseDto:
    return await use_case.execute(auth_context, patient_id, payload)
