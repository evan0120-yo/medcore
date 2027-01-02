from datetime import date
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query, status

from medhub_api.common.enums.account_scope import AccountScope
from medhub_api.common.security.auth_context import AuthContext
from medhub_api.common.security.permissions import Permission
from medhub_api.modules.auth.guards import require_permissions
from medhub_api.modules.registration.controller_dependencies import (
    get_cancel_registration_use_case,
    get_create_registration_use_case,
    get_get_registration_detail_query_use_case,
    get_list_registration_sessions_query_use_case,
    get_list_registrations_query_use_case,
    get_reschedule_registration_use_case,
)
from medhub_api.modules.registration.dto.registration_dto import (
    CancelRegistrationRequestDto,
    CreateRegistrationRequestDto,
    RegistrationDetailResponseDto,
    RegistrationItemDto,
    RegistrationListResponseDto,
    RegistrationSessionListResponseDto,
    RescheduleRegistrationRequestDto,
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
from medhub_api.modules.schedule.enums.schedule_enums import SessionStatus

router = APIRouter(prefix="/registrations", tags=["registration"])


# ---------------------------------------------------------------------------
# 群組 1：掛號查詢、診次即時名額摘要與單筆詳情（3 APIs，刻意排除純藥師與平台）
# ---------------------------------------------------------------------------


@router.get(
    "/sessions",
    response_model=RegistrationSessionListResponseDto,
    summary="查詢掛號用門診診次即時名額摘要",
)
async def list_registration_sessions(
    auth_context: Annotated[
        AuthContext,
        Depends(
            require_permissions(
                Permission.REGISTRATION_MANAGE,
                Permission.QUEUE_MANAGE,
                Permission.CLINIC_SCHEDULE_MANAGE,
                expected_scope=AccountScope.CLINIC,
                require_all=False,
            )
        ),
    ],
    use_case: Annotated[
        ListRegistrationSessionsQueryUseCase,
        Depends(get_list_registration_sessions_query_use_case),
    ],
    start_date: Annotated[date | None, Query(alias="startDate")] = None,
    end_date: Annotated[date | None, Query(alias="endDate")] = None,
    room_id: Annotated[UUID | None, Query(alias="roomId")] = None,
    practitioner_id: Annotated[UUID | None, Query(alias="practitionerId")] = None,
    session_status: Annotated[SessionStatus | None, Query(alias="status")] = None,
) -> RegistrationSessionListResponseDto:
    return await use_case.execute(
        auth_context,
        start_date=start_date,
        end_date=end_date,
        room_id=room_id,
        practitioner_id=practitioner_id,
        status=session_status,
    )


@router.get(
    "",
    response_model=RegistrationListResponseDto,
    summary="查詢掛號清單／停診待改約聯絡清單",
)
async def list_registrations(
    auth_context: Annotated[
        AuthContext,
        Depends(
            require_permissions(
                Permission.REGISTRATION_MANAGE,
                Permission.QUEUE_MANAGE,
                Permission.CLINIC_SCHEDULE_MANAGE,
                expected_scope=AccountScope.CLINIC,
                require_all=False,
            )
        ),
    ],
    use_case: Annotated[
        ListRegistrationsQueryUseCase,
        Depends(get_list_registrations_query_use_case),
    ],
    session_id: Annotated[UUID | None, Query(alias="sessionId")] = None,
    patient_id: Annotated[UUID | None, Query(alias="patientId")] = None,
    start_date: Annotated[date | None, Query(alias="startDate")] = None,
    end_date: Annotated[date | None, Query(alias="endDate")] = None,
    registration_status: Annotated[list[str] | None, Query(alias="status")] = None,
    keyword: Annotated[str | None, Query()] = None,
) -> RegistrationListResponseDto:
    return await use_case.execute(
        auth_context,
        session_id=session_id,
        patient_id=patient_id,
        start_date=start_date,
        end_date=end_date,
        raw_statuses=registration_status,
        keyword=keyword,
    )


@router.get(
    "/{registration_id}",
    response_model=RegistrationDetailResponseDto,
    summary="取得單筆掛號詳情、改掛歷史軌跡與前端能力旗標",
)
async def get_registration_detail(
    registration_id: UUID,
    auth_context: Annotated[
        AuthContext,
        Depends(
            require_permissions(
                Permission.REGISTRATION_MANAGE,
                Permission.QUEUE_MANAGE,
                Permission.CLINIC_SCHEDULE_MANAGE,
                expected_scope=AccountScope.CLINIC,
                require_all=False,
            )
        ),
    ],
    use_case: Annotated[
        GetRegistrationDetailQueryUseCase,
        Depends(get_get_registration_detail_query_use_case),
    ],
) -> RegistrationDetailResponseDto:
    return await use_case.execute(auth_context, registration_id)


# ---------------------------------------------------------------------------
# 群組 2：雙軌建立掛號、防死鎖原子改掛與留痕退掛（3 APIs，嚴格鎖 REGISTRATION_MANAGE）
# ---------------------------------------------------------------------------


@router.post(
    "",
    response_model=RegistrationItemDto,
    status_code=status.HTTP_201_CREATED,
    summary="雙軌建立掛號（預約／現場，含額滿加號與原子發號）",
)
async def create_registration(
    payload: CreateRegistrationRequestDto,
    auth_context: Annotated[
        AuthContext,
        Depends(
            require_permissions(
                Permission.REGISTRATION_MANAGE,
                expected_scope=AccountScope.CLINIC,
            )
        ),
    ],
    use_case: Annotated[CreateRegistrationUseCase, Depends(get_create_registration_use_case)],
) -> RegistrationItemDto:
    return await use_case.execute(auth_context, payload)


@router.post(
    "/{registration_id}/reschedule",
    response_model=RegistrationDetailResponseDto,
    summary="單筆併發原子跨診次改掛／停診待改約改約",
)
async def reschedule_registration(
    registration_id: UUID,
    payload: RescheduleRegistrationRequestDto,
    auth_context: Annotated[
        AuthContext,
        Depends(
            require_permissions(
                Permission.REGISTRATION_MANAGE,
                expected_scope=AccountScope.CLINIC,
            )
        ),
    ],
    use_case: Annotated[
        RescheduleRegistrationUseCase,
        Depends(get_reschedule_registration_use_case),
    ],
) -> RegistrationDetailResponseDto:
    return await use_case.execute(auth_context, registration_id, payload)


@router.post(
    "/{registration_id}/cancel",
    response_model=RegistrationItemDto,
    summary="看診前留痕退掛（禁硬刪、原診次號序永不回填）",
)
async def cancel_registration(
    registration_id: UUID,
    payload: CancelRegistrationRequestDto,
    auth_context: Annotated[
        AuthContext,
        Depends(
            require_permissions(
                Permission.REGISTRATION_MANAGE,
                expected_scope=AccountScope.CLINIC,
            )
        ),
    ],
    use_case: Annotated[CancelRegistrationUseCase, Depends(get_cancel_registration_use_case)],
) -> RegistrationItemDto:
    return await use_case.execute(auth_context, registration_id, payload)
