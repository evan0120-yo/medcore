from typing import Annotated

from fastapi import APIRouter, Depends

from medhub_api.common.enums.account_scope import AccountScope
from medhub_api.common.security.auth_context import AuthContext
from medhub_api.common.security.permissions import Permission
from medhub_api.modules.auth.guards import require_permissions
from medhub_api.modules.clinic.controller_dependencies import (
    get_clinic_field_settings_query_use_case,
    get_clinic_policies_query_use_case,
    get_clinic_profile_query_use_case,
    get_update_clinic_field_settings_use_case,
    get_update_clinic_policies_use_case,
    get_update_clinic_profile_use_case,
)
from medhub_api.modules.clinic.dto.clinic_settings_dto import (
    ClinicFieldSettingsResponseDto,
    ClinicPoliciesResponseDto,
    ClinicProfileResponseDto,
    UpdateClinicFieldSettingsRequestDto,
    UpdateClinicPoliciesRequestDto,
    UpdateClinicProfileRequestDto,
)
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

router = APIRouter(prefix="/clinic", tags=["clinic"])


@router.get(
    "/profile",
    response_model=ClinicProfileResponseDto,
    summary="取得診所基本資料與診所端欄位規則",
)
async def get_clinic_profile(
    auth_context: Annotated[
        AuthContext,
        Depends(
            require_permissions(
                Permission.CLINIC_PROFILE_READ,
                expected_scope=AccountScope.CLINIC,
            )
        ),
    ],
    use_case: Annotated[GetClinicProfileQueryUseCase, Depends(get_clinic_profile_query_use_case)],
) -> ClinicProfileResponseDto:
    return await use_case.execute(auth_context)


@router.patch(
    "/profile",
    response_model=ClinicProfileResponseDto,
    summary="更新診所基本資料（含診所預設語系）",
)
async def update_clinic_profile(
    payload: UpdateClinicProfileRequestDto,
    auth_context: Annotated[
        AuthContext,
        Depends(
            require_permissions(
                Permission.CLINIC_PROFILE_MANAGE,
                expected_scope=AccountScope.CLINIC,
            )
        ),
    ],
    use_case: Annotated[UpdateClinicProfileUseCase, Depends(get_update_clinic_profile_use_case)],
) -> ClinicProfileResponseDto:
    return await use_case.execute(auth_context, payload)


@router.get(
    "/field-settings",
    response_model=ClinicFieldSettingsResponseDto,
    summary="取得後台表單欄位顯示／必填規則",
)
async def get_clinic_field_settings(
    auth_context: Annotated[
        AuthContext,
        Depends(
            require_permissions(
                Permission.CLINIC_PROFILE_READ,
                Permission.STAFF_MANAGE_GENERAL,
                Permission.STAFF_MANAGE_ALL,
                Permission.PATIENT_READ,
                Permission.PATIENT_MANAGE,
                Permission.CLINICAL_BACKGROUND_EDIT,
                expected_scope=AccountScope.CLINIC,
                require_all=False,
            )
        ),
    ],
    use_case: Annotated[
        GetClinicFieldSettingsQueryUseCase,
        Depends(get_clinic_field_settings_query_use_case),
    ],
) -> ClinicFieldSettingsResponseDto:
    return await use_case.execute(auth_context)


@router.put(
    "/field-settings",
    response_model=ClinicFieldSettingsResponseDto,
    summary="整批更新預置擴充欄位顯示／必填規則",
)
async def update_clinic_field_settings(
    payload: UpdateClinicFieldSettingsRequestDto,
    auth_context: Annotated[
        AuthContext,
        Depends(
            require_permissions(
                Permission.CLINIC_PROFILE_MANAGE,
                expected_scope=AccountScope.CLINIC,
            )
        ),
    ],
    use_case: Annotated[
        UpdateClinicFieldSettingsUseCase,
        Depends(get_update_clinic_field_settings_use_case),
    ],
) -> ClinicFieldSettingsResponseDto:
    return await use_case.execute(auth_context, payload)


@router.get(
    "/policies",
    response_model=ClinicPoliciesResponseDto,
    summary="取得高權限政策開關與防鎖死安全指標",
)
async def get_clinic_policies(
    auth_context: Annotated[
        AuthContext,
        Depends(
            require_permissions(
                Permission.CLINIC_POLICY_MANAGE,
                expected_scope=AccountScope.CLINIC,
            )
        ),
    ],
    use_case: Annotated[GetClinicPoliciesQueryUseCase, Depends(get_clinic_policies_query_use_case)],
) -> ClinicPoliciesResponseDto:
    return await use_case.execute(auth_context)


@router.patch(
    "/policies",
    response_model=ClinicPoliciesResponseDto,
    summary="更新高權限政策開關（含 E3/E4 防鎖死與併發鎖）",
)
async def update_clinic_policies(
    payload: UpdateClinicPoliciesRequestDto,
    auth_context: Annotated[
        AuthContext,
        Depends(
            require_permissions(
                Permission.CLINIC_POLICY_MANAGE,
                expected_scope=AccountScope.CLINIC,
            )
        ),
    ],
    use_case: Annotated[UpdateClinicPoliciesUseCase, Depends(get_update_clinic_policies_use_case)],
) -> ClinicPoliciesResponseDto:
    return await use_case.execute(auth_context, payload)
