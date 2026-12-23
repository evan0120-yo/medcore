from typing import Annotated

from fastapi import APIRouter, Depends, Request, Response

from medhub_api.common.config import Settings
from medhub_api.common.security.auth_context import AuthContext
from medhub_api.common.utils.cookie_utils import clear_session_cookie, set_session_cookie
from medhub_api.modules.auth.dependencies import (
    get_auth_settings,
    get_current_user_profile_query_use_case,
    get_login_options_query_use_case,
    get_login_with_badge_use_case,
    get_login_with_password_use_case,
    get_logout_all_devices_use_case,
    get_logout_use_case,
)
from medhub_api.modules.auth.dto.auth_dto import (
    BadgeLoginRequestDto,
    CurrentUserResponseDto,
    LoginOptionsResponseDto,
    LogoutAllResponseDto,
    MessageResponseDto,
    PasswordLoginRequestDto,
)
from medhub_api.modules.auth.guards import get_authenticated_user_allow_password_change
from medhub_api.modules.auth.use_cases.commands.login_with_badge_use_case import (
    LoginWithBadgeCommand,
    LoginWithBadgeUseCase,
)
from medhub_api.modules.auth.use_cases.commands.login_with_password_use_case import (
    LoginWithPasswordCommand,
    LoginWithPasswordUseCase,
)
from medhub_api.modules.auth.use_cases.commands.logout_all_devices_use_case import (
    LogoutAllDevicesUseCase,
)
from medhub_api.modules.auth.use_cases.commands.logout_use_case import LogoutUseCase
from medhub_api.modules.auth.use_cases.queries.get_current_user_profile_query_use_case import (
    GetCurrentUserProfileQueryUseCase,
)
from medhub_api.modules.auth.use_cases.queries.get_login_options_query_use_case import (
    GetLoginOptionsQueryUseCase,
)

router = APIRouter(prefix="/auth", tags=["auth"])


def _extract_client_meta(request: Request) -> tuple[str | None, str | None]:
    ip_address = request.client.host if request.client is not None else None
    user_agent = request.headers.get("user-agent")
    return ip_address, user_agent


@router.get(
    "/login-options",
    response_model=LoginOptionsResponseDto,
    summary="取得診所登入選項與預設語系",
)
async def get_login_options(
    use_case: Annotated[GetLoginOptionsQueryUseCase, Depends(get_login_options_query_use_case)],
) -> LoginOptionsResponseDto:
    return await use_case.execute()


@router.post(
    "/login/password",
    response_model=CurrentUserResponseDto,
    summary="診所帳號密碼登入（含 E6 救援通道）",
)
async def login_with_password(
    payload: PasswordLoginRequestDto,
    request: Request,
    response: Response,
    settings: Annotated[Settings, Depends(get_auth_settings)],
    use_case: Annotated[LoginWithPasswordUseCase, Depends(get_login_with_password_use_case)],
) -> CurrentUserResponseDto:
    ip_address, user_agent = _extract_client_meta(request)
    result = await use_case.execute(
        LoginWithPasswordCommand(
            email=payload.email,
            password=payload.password,
            ip_address=ip_address,
            user_agent=user_agent,
        )
    )
    set_session_cookie(response, settings=settings, session_id=result.session_id)
    return result.user


@router.post(
    "/login/badge",
    response_model=CurrentUserResponseDto,
    summary="診所員工卡純刷卡登入",
)
async def login_with_badge(
    payload: BadgeLoginRequestDto,
    request: Request,
    response: Response,
    settings: Annotated[Settings, Depends(get_auth_settings)],
    use_case: Annotated[LoginWithBadgeUseCase, Depends(get_login_with_badge_use_case)],
) -> CurrentUserResponseDto:
    ip_address, user_agent = _extract_client_meta(request)
    result = await use_case.execute(
        LoginWithBadgeCommand(
            badge_code=payload.badge_code,
            ip_address=ip_address,
            user_agent=user_agent,
        )
    )
    set_session_cookie(response, settings=settings, session_id=result.session_id)
    return result.user


@router.get(
    "/me",
    response_model=CurrentUserResponseDto,
    summary="取得目前登入者資訊與權限上下文",
)
async def get_me(
    auth_context: Annotated[AuthContext, Depends(get_authenticated_user_allow_password_change)],
    use_case: Annotated[
        GetCurrentUserProfileQueryUseCase,
        Depends(get_current_user_profile_query_use_case),
    ],
) -> CurrentUserResponseDto:
    return await use_case.execute(auth_context)


@router.post(
    "/logout",
    response_model=MessageResponseDto,
    summary="單裝置登出",
)
async def logout(
    response: Response,
    settings: Annotated[Settings, Depends(get_auth_settings)],
    auth_context: Annotated[AuthContext, Depends(get_authenticated_user_allow_password_change)],
    use_case: Annotated[LogoutUseCase, Depends(get_logout_use_case)],
) -> MessageResponseDto:
    result = await use_case.execute(auth_context)
    clear_session_cookie(response, settings=settings)
    return result


@router.post(
    "/logout-all",
    response_model=LogoutAllResponseDto,
    summary="一鍵登出全部裝置",
)
async def logout_all(
    response: Response,
    settings: Annotated[Settings, Depends(get_auth_settings)],
    auth_context: Annotated[AuthContext, Depends(get_authenticated_user_allow_password_change)],
    use_case: Annotated[LogoutAllDevicesUseCase, Depends(get_logout_all_devices_use_case)],
) -> LogoutAllResponseDto:
    result = await use_case.execute(auth_context)
    clear_session_cookie(response, settings=settings)
    return result
