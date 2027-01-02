from datetime import date
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Response, status

from medhub_api.common.enums.account_scope import AccountScope
from medhub_api.common.security.auth_context import AuthContext
from medhub_api.common.security.permissions import Permission
from medhub_api.modules.auth.guards import require_permissions
from medhub_api.modules.schedule.controller_dependencies import (
    get_apply_weekly_templates_use_case,
    get_create_room_use_case,
    get_create_session_use_case,
    get_create_shift_template_use_case,
    get_create_weekly_template_use_case,
    get_delete_weekly_template_use_case,
    get_list_practitioners_use_case,
    get_list_rooms_use_case,
    get_list_sessions_use_case,
    get_list_shift_templates_use_case,
    get_list_weekly_templates_use_case,
    get_substitute_session_practitioner_use_case,
    get_suspend_session_use_case,
    get_update_room_use_case,
    get_update_session_use_case,
    get_update_shift_overlap_priorities_use_case,
    get_update_shift_template_use_case,
    get_update_weekly_template_use_case,
)
from medhub_api.modules.schedule.dto.schedule_dto import (
    ApplyWeeklyTemplatesRequestDto,
    ApplyWeeklyTemplatesResponseDto,
    ClinicRoomDto,
    ClinicRoomListResponseDto,
    ClinicSessionDto,
    ClinicSessionListResponseDto,
    ClinicSessionMutationResponseDto,
    CreateRoomRequestDto,
    CreateSessionRequestDto,
    CreateShiftTemplateRequestDto,
    CreateWeeklyTemplateRequestDto,
    SchedulablePractitionerListResponseDto,
    ShiftTemplateListResponseDto,
    ShiftTemplateMutationResponseDto,
    SubstituteSessionPractitionerRequestDto,
    SuspendSessionRequestDto,
    SuspendSessionResponseDto,
    UpdateRoomRequestDto,
    UpdateSessionRequestDto,
    UpdateShiftOverlapPrioritiesRequestDto,
    UpdateShiftTemplateRequestDto,
    UpdateWeeklyTemplateRequestDto,
    WeeklyScheduleTemplateListResponseDto,
    WeeklyScheduleTemplateMutationResponseDto,
)
from medhub_api.modules.schedule.enums.schedule_enums import SessionStatus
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

# 診間與班別嚴禁設立任何 DELETE 端點（對齊 02_02/D-02 軟停用歷史保護）
router = APIRouter(prefix="/schedule", tags=["schedule"])


# ---------------------------------------------------------------------------
# 群組 1：診間維護（3 APIs）
# ---------------------------------------------------------------------------


@router.get(
    "/rooms",
    response_model=ClinicRoomListResponseDto,
    summary="查詢本診所診間清單",
)
async def list_rooms(
    auth_context: Annotated[
        AuthContext,
        Depends(
            require_permissions(
                Permission.CLINIC_SCHEDULE_MANAGE,
                Permission.REGISTRATION_MANAGE,
                Permission.QUEUE_MANAGE,
                Permission.PATIENT_READ,
                expected_scope=AccountScope.CLINIC,
                require_all=False,
            )
        ),
    ],
    use_case: Annotated[ListRoomsUseCase, Depends(get_list_rooms_use_case)],
    include_inactive: Annotated[bool, Query(alias="includeInactive")] = True,
) -> ClinicRoomListResponseDto:
    return await use_case.execute(auth_context, include_inactive=include_inactive)


@router.post(
    "/rooms",
    response_model=ClinicRoomDto,
    status_code=status.HTTP_201_CREATED,
    summary="新增診間",
)
async def create_room(
    payload: CreateRoomRequestDto,
    auth_context: Annotated[
        AuthContext,
        Depends(
            require_permissions(
                Permission.CLINIC_SCHEDULE_MANAGE,
                expected_scope=AccountScope.CLINIC,
            )
        ),
    ],
    use_case: Annotated[CreateRoomUseCase, Depends(get_create_room_use_case)],
) -> ClinicRoomDto:
    return await use_case.execute(auth_context, payload)


@router.patch(
    "/rooms/{room_id}",
    response_model=ClinicRoomDto,
    summary="編輯或軟停用／重新啟用診間",
)
async def update_room(
    room_id: UUID,
    payload: UpdateRoomRequestDto,
    auth_context: Annotated[
        AuthContext,
        Depends(
            require_permissions(
                Permission.CLINIC_SCHEDULE_MANAGE,
                expected_scope=AccountScope.CLINIC,
            )
        ),
    ],
    use_case: Annotated[UpdateRoomUseCase, Depends(get_update_room_use_case)],
) -> ClinicRoomDto:
    return await use_case.execute(auth_context, room_id, payload)


# ---------------------------------------------------------------------------
# 群組 2：動態班別時段與交錯派單優先序（4 APIs）
# ---------------------------------------------------------------------------


@router.get(
    "/shift-templates",
    response_model=ShiftTemplateListResponseDto,
    summary="查詢動態班別與半開區間交錯群組",
)
async def list_shift_templates(
    auth_context: Annotated[
        AuthContext,
        Depends(
            require_permissions(
                Permission.CLINIC_SCHEDULE_MANAGE,
                Permission.REGISTRATION_MANAGE,
                Permission.QUEUE_MANAGE,
                Permission.PATIENT_READ,
                expected_scope=AccountScope.CLINIC,
                require_all=False,
            )
        ),
    ],
    use_case: Annotated[ListShiftTemplatesUseCase, Depends(get_list_shift_templates_use_case)],
    include_inactive: Annotated[bool, Query(alias="includeInactive")] = True,
) -> ShiftTemplateListResponseDto:
    return await use_case.execute(auth_context, include_inactive=include_inactive)


@router.post(
    "/shift-templates",
    response_model=ShiftTemplateMutationResponseDto,
    status_code=status.HTTP_201_CREATED,
    summary="新增自訂動態班別",
)
async def create_shift_template(
    payload: CreateShiftTemplateRequestDto,
    auth_context: Annotated[
        AuthContext,
        Depends(
            require_permissions(
                Permission.CLINIC_SCHEDULE_MANAGE,
                expected_scope=AccountScope.CLINIC,
            )
        ),
    ],
    use_case: Annotated[CreateShiftTemplateUseCase, Depends(get_create_shift_template_use_case)],
) -> ShiftTemplateMutationResponseDto:
    return await use_case.execute(auth_context, payload)


@router.put(
    "/shift-templates/overlap-priorities",
    response_model=ShiftTemplateListResponseDto,
    summary="批次原子更新交錯班別派單優先序",
)
async def update_shift_overlap_priorities(
    payload: UpdateShiftOverlapPrioritiesRequestDto,
    auth_context: Annotated[
        AuthContext,
        Depends(
            require_permissions(
                Permission.CLINIC_SCHEDULE_MANAGE,
                expected_scope=AccountScope.CLINIC,
            )
        ),
    ],
    use_case: Annotated[
        UpdateShiftOverlapPrioritiesUseCase,
        Depends(get_update_shift_overlap_priorities_use_case),
    ],
) -> ShiftTemplateListResponseDto:
    return await use_case.execute(auth_context, payload)


@router.patch(
    "/shift-templates/{shift_template_id}",
    response_model=ShiftTemplateMutationResponseDto,
    summary="編輯或軟停用／重新啟用班別模板",
)
async def update_shift_template(
    shift_template_id: UUID,
    payload: UpdateShiftTemplateRequestDto,
    auth_context: Annotated[
        AuthContext,
        Depends(
            require_permissions(
                Permission.CLINIC_SCHEDULE_MANAGE,
                expected_scope=AccountScope.CLINIC,
            )
        ),
    ],
    use_case: Annotated[UpdateShiftTemplateUseCase, Depends(get_update_shift_template_use_case)],
) -> ShiftTemplateMutationResponseDto:
    return await use_case.execute(auth_context, shift_template_id, payload)


# ---------------------------------------------------------------------------
# 群組 3：主診人員選單、每週固定門診範本與一鍵冪等套用（6 APIs）
# ---------------------------------------------------------------------------


@router.get(
    "/practitioners",
    response_model=SchedulablePractitionerListResponseDto,
    summary="查詢本診所可開診主診人員清單（ENCOUNTER_WRITE 能力驅動）",
)
async def list_practitioners(
    auth_context: Annotated[
        AuthContext,
        Depends(
            require_permissions(
                Permission.CLINIC_SCHEDULE_MANAGE,
                Permission.REGISTRATION_MANAGE,
                expected_scope=AccountScope.CLINIC,
                require_all=False,
            )
        ),
    ],
    use_case: Annotated[ListPractitionersUseCase, Depends(get_list_practitioners_use_case)],
) -> SchedulablePractitionerListResponseDto:
    return await use_case.execute(auth_context)


@router.get(
    "/weekly-templates",
    response_model=WeeklyScheduleTemplateListResponseDto,
    summary="查詢每週固定門診表範本",
)
async def list_weekly_templates(
    auth_context: Annotated[
        AuthContext,
        Depends(
            require_permissions(
                Permission.CLINIC_SCHEDULE_MANAGE,
                expected_scope=AccountScope.CLINIC,
            )
        ),
    ],
    use_case: Annotated[ListWeeklyTemplatesUseCase, Depends(get_list_weekly_templates_use_case)],
) -> WeeklyScheduleTemplateListResponseDto:
    return await use_case.execute(auth_context)


@router.post(
    "/weekly-templates",
    response_model=WeeklyScheduleTemplateMutationResponseDto,
    status_code=status.HTTP_201_CREATED,
    summary="新增每週固定門診範本規則",
)
async def create_weekly_template(
    payload: CreateWeeklyTemplateRequestDto,
    auth_context: Annotated[
        AuthContext,
        Depends(
            require_permissions(
                Permission.CLINIC_SCHEDULE_MANAGE,
                expected_scope=AccountScope.CLINIC,
            )
        ),
    ],
    use_case: Annotated[CreateWeeklyTemplateUseCase, Depends(get_create_weekly_template_use_case)],
) -> WeeklyScheduleTemplateMutationResponseDto:
    return await use_case.execute(auth_context, payload)


@router.post(
    "/weekly-templates/apply",
    response_model=ApplyWeeklyTemplatesResponseDto,
    summary="一鍵冪等套用週表範本產生指定區間診次",
)
async def apply_weekly_templates(
    payload: ApplyWeeklyTemplatesRequestDto,
    auth_context: Annotated[
        AuthContext,
        Depends(
            require_permissions(
                Permission.CLINIC_SCHEDULE_MANAGE,
                expected_scope=AccountScope.CLINIC,
            )
        ),
    ],
    use_case: Annotated[ApplyWeeklyTemplatesUseCase, Depends(get_apply_weekly_templates_use_case)],
) -> ApplyWeeklyTemplatesResponseDto:
    return await use_case.execute(auth_context, payload)


@router.patch(
    "/weekly-templates/{template_id}",
    response_model=WeeklyScheduleTemplateMutationResponseDto,
    summary="編輯或切換每週固定門診範本規則",
)
async def update_weekly_template(
    template_id: UUID,
    payload: UpdateWeeklyTemplateRequestDto,
    auth_context: Annotated[
        AuthContext,
        Depends(
            require_permissions(
                Permission.CLINIC_SCHEDULE_MANAGE,
                expected_scope=AccountScope.CLINIC,
            )
        ),
    ],
    use_case: Annotated[UpdateWeeklyTemplateUseCase, Depends(get_update_weekly_template_use_case)],
) -> WeeklyScheduleTemplateMutationResponseDto:
    return await use_case.execute(auth_context, template_id, payload)


@router.delete(
    "/weekly-templates/{template_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    response_class=Response,
    summary="移除每週固定門診範本規則",
)
async def delete_weekly_template(
    template_id: UUID,
    auth_context: Annotated[
        AuthContext,
        Depends(
            require_permissions(
                Permission.CLINIC_SCHEDULE_MANAGE,
                expected_scope=AccountScope.CLINIC,
            )
        ),
    ],
    use_case: Annotated[DeleteWeeklyTemplateUseCase, Depends(get_delete_weekly_template_use_case)],
) -> Response:
    await use_case.execute(auth_context, template_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# ---------------------------------------------------------------------------
# 群組 4：門診診次管理、整診代診與停診骨架（5 APIs）
# ---------------------------------------------------------------------------


@router.get(
    "/sessions",
    response_model=ClinicSessionListResponseDto,
    summary="查詢門診診次清單（含歷史快照）",
)
async def list_sessions(
    auth_context: Annotated[
        AuthContext,
        Depends(
            require_permissions(
                Permission.CLINIC_SCHEDULE_MANAGE,
                Permission.REGISTRATION_MANAGE,
                Permission.QUEUE_MANAGE,
                Permission.PATIENT_READ,
                expected_scope=AccountScope.CLINIC,
                require_all=False,
            )
        ),
    ],
    use_case: Annotated[ListSessionsUseCase, Depends(get_list_sessions_use_case)],
    start_date: Annotated[date, Query(alias="startDate")],
    end_date: Annotated[date, Query(alias="endDate")],
    room_id: Annotated[UUID | None, Query(alias="roomId")] = None,
    practitioner_id: Annotated[UUID | None, Query(alias="practitionerId")] = None,
    session_status: Annotated[SessionStatus | None, Query(alias="status")] = None,
) -> ClinicSessionListResponseDto:
    return await use_case.execute(
        auth_context,
        start_date=start_date,
        end_date=end_date,
        room_id=room_id,
        practitioner_id=practitioner_id,
        status=session_status,
    )


@router.post(
    "/sessions",
    response_model=ClinicSessionMutationResponseDto,
    status_code=status.HTTP_201_CREATED,
    summary="開設單一門診診次",
)
async def create_session(
    payload: CreateSessionRequestDto,
    auth_context: Annotated[
        AuthContext,
        Depends(
            require_permissions(
                Permission.CLINIC_SCHEDULE_MANAGE,
                expected_scope=AccountScope.CLINIC,
            )
        ),
    ],
    use_case: Annotated[CreateSessionUseCase, Depends(get_create_session_use_case)],
) -> ClinicSessionMutationResponseDto:
    return await use_case.execute(auth_context, payload)


@router.patch(
    "/sessions/{session_id}",
    response_model=ClinicSessionDto,
    summary="編輯 OPEN 診次名額上限與備註",
)
async def update_session(
    session_id: UUID,
    payload: UpdateSessionRequestDto,
    auth_context: Annotated[
        AuthContext,
        Depends(
            require_permissions(
                Permission.CLINIC_SCHEDULE_MANAGE,
                expected_scope=AccountScope.CLINIC,
            )
        ),
    ],
    use_case: Annotated[UpdateSessionUseCase, Depends(get_update_session_use_case)],
) -> ClinicSessionDto:
    return await use_case.execute(auth_context, session_id, payload)


@router.post(
    "/sessions/{session_id}/substitute",
    response_model=ClinicSessionMutationResponseDto,
    summary="整診代診（更換當班主診人員）",
)
async def substitute_session_practitioner(
    session_id: UUID,
    payload: SubstituteSessionPractitionerRequestDto,
    auth_context: Annotated[
        AuthContext,
        Depends(
            require_permissions(
                Permission.CLINIC_SCHEDULE_MANAGE,
                expected_scope=AccountScope.CLINIC,
            )
        ),
    ],
    use_case: Annotated[
        SubstituteSessionPractitionerUseCase,
        Depends(get_substitute_session_practitioner_use_case),
    ],
) -> ClinicSessionMutationResponseDto:
    return await use_case.execute(auth_context, session_id, payload)


@router.post(
    "/sessions/{session_id}/suspend",
    response_model=SuspendSessionResponseDto,
    summary="停診或優雅停診收尾（依策略轉 SUSPENDED/SUSPENDING 並同交易將未進診間預約轉暫停待改約）",
)
async def suspend_session(
    session_id: UUID,
    payload: SuspendSessionRequestDto,
    auth_context: Annotated[
        AuthContext,
        Depends(
            require_permissions(
                Permission.CLINIC_SCHEDULE_MANAGE,
                expected_scope=AccountScope.CLINIC,
            )
        ),
    ],
    use_case: Annotated[SuspendSessionUseCase, Depends(get_suspend_session_use_case)],
) -> SuspendSessionResponseDto:
    return await use_case.execute(auth_context, session_id, payload)
