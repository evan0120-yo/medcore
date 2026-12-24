from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Path, Request, Response, status

from medhub_api.common.config import Settings
from medhub_api.common.enums.account_scope import AccountScope
from medhub_api.common.security.auth_context import AuthContext
from medhub_api.common.security.permissions import Permission
from medhub_api.common.utils.cookie_utils import set_session_cookie
from medhub_api.modules.auth.dto.auth_dto import CurrentUserResponseDto
from medhub_api.modules.auth.guards import require_permissions
from medhub_api.modules.platform.dependencies import (
    get_platform_create_clinic_owner_use_case,
    get_platform_list_clinic_owners_query_use_case,
    get_platform_login_use_case,
    get_platform_rescue_clinic_owner_use_case,
    get_platform_settings,
)
from medhub_api.modules.platform.dto.platform_dto import (
    CreateClinicOwnerRequestDto,
    CreateClinicOwnerResponseDto,
    PlatformClinicOwnerListResponseDto,
    PlatformLoginRequestDto,
    RescueClinicOwnerRequestDto,
    RescueClinicOwnerResponseDto,
)
from medhub_api.modules.platform.use_cases.commands.platform_create_clinic_owner_use_case import (
    PlatformCreateClinicOwnerCommand,
    PlatformCreateClinicOwnerUseCase,
)
from medhub_api.modules.platform.use_cases.commands.platform_login_use_case import (
    PlatformLoginCommand,
    PlatformLoginUseCase,
)
from medhub_api.modules.platform.use_cases.commands.platform_rescue_clinic_owner_use_case import (
    PlatformRescueClinicOwnerCommand,
    PlatformRescueClinicOwnerUseCase,
)
from medhub_api.modules.platform.use_cases.queries.platform_list_clinic_owners_query_use_case import (
    PlatformListClinicOwnersQueryUseCase,
)

router = APIRouter(prefix="/platform", tags=["platform"])


@router.post(
    "/auth/login",
    response_model=CurrentUserResponseDto,
    summary="平台管理員獨立登入（不受診所登入政策開關影響）",
)
async def platform_login(
    payload: PlatformLoginRequestDto,
    request: Request,
    response: Response,
    settings: Annotated[Settings, Depends(get_platform_settings)],
    use_case: Annotated[PlatformLoginUseCase, Depends(get_platform_login_use_case)],
) -> CurrentUserResponseDto:
    ip_address = request.client.host if request.client is not None else None
    user_agent = request.headers.get("user-agent")
    result = await use_case.execute(
        PlatformLoginCommand(
            email=payload.email,
            password=payload.password,
            ip_address=ip_address,
            user_agent=user_agent,
        )
    )
    set_session_cookie(response, settings=settings, session_id=result.session_id)
    return result.user


@router.get(
    "/clinic-owners",
    response_model=PlatformClinicOwnerListResponseDto,
    summary="查詢診所負責人清單與登入模式摘要",
)
async def list_clinic_owners(
    _auth_context: Annotated[
        AuthContext,
        Depends(
            require_permissions(
                Permission.PLATFORM_OWNER_MANAGE,
                expected_scope=AccountScope.PLATFORM,
            )
        ),
    ],
    use_case: Annotated[
        PlatformListClinicOwnersQueryUseCase,
        Depends(get_platform_list_clinic_owners_query_use_case),
    ],
) -> PlatformClinicOwnerListResponseDto:
    return await use_case.execute()


@router.post(
    "/clinic-owners",
    response_model=CreateClinicOwnerResponseDto,
    status_code=status.HTTP_201_CREATED,
    summary="建立診所負責人與一次性臨時密碼",
)
async def create_clinic_owner(
    payload: CreateClinicOwnerRequestDto,
    auth_context: Annotated[
        AuthContext,
        Depends(
            require_permissions(
                Permission.PLATFORM_OWNER_MANAGE,
                expected_scope=AccountScope.PLATFORM,
            )
        ),
    ],
    use_case: Annotated[
        PlatformCreateClinicOwnerUseCase,
        Depends(get_platform_create_clinic_owner_use_case),
    ],
) -> CreateClinicOwnerResponseDto:
    return await use_case.execute(
        PlatformCreateClinicOwnerCommand(
            auth_context=auth_context,
            email=payload.email,
            display_name=payload.display_name,
        )
    )


@router.post(
    "/clinic-owners/{userId}/rescue",
    response_model=RescueClinicOwnerResponseDto,
    summary="E6 緊急救援診所負責人（重設臨時密碼＋開啟 24h 個人帳密通道）",
)
async def rescue_clinic_owner(
    payload: RescueClinicOwnerRequestDto,
    auth_context: Annotated[
        AuthContext,
        Depends(
            require_permissions(
                Permission.PLATFORM_OWNER_RESCUE,
                expected_scope=AccountScope.PLATFORM,
            )
        ),
    ],
    use_case: Annotated[
        PlatformRescueClinicOwnerUseCase,
        Depends(get_platform_rescue_clinic_owner_use_case),
    ],
    user_id: Annotated[UUID, Path(alias="userId")],
) -> RescueClinicOwnerResponseDto:
    return await use_case.execute(
        PlatformRescueClinicOwnerCommand(
            auth_context=auth_context,
            target_user_id=user_id,
            reason=payload.reason,
        )
    )
