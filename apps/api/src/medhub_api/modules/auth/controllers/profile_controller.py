from typing import Annotated

from fastapi import APIRouter, Depends, Response

from medhub_api.common.config import Settings
from medhub_api.common.security.auth_context import AuthContext
from medhub_api.common.utils.cookie_utils import set_session_cookie
from medhub_api.modules.auth.dependencies import (
    get_auth_settings,
    get_change_own_password_use_case,
    get_update_own_locale_use_case,
)
from medhub_api.modules.auth.dto.auth_dto import (
    ChangePasswordRequestDto,
    CurrentUserResponseDto,
    UpdateLocaleRequestDto,
    UpdateLocaleResponseDto,
)
from medhub_api.modules.auth.guards import (
    get_authenticated_user_allow_password_change,
    get_current_user,
)
from medhub_api.modules.auth.use_cases.commands.change_own_password_use_case import (
    ChangeOwnPasswordCommand,
    ChangeOwnPasswordUseCase,
)
from medhub_api.modules.auth.use_cases.commands.update_own_locale_use_case import (
    UpdateOwnLocaleCommand,
    UpdateOwnLocaleUseCase,
)

router = APIRouter(prefix="/me", tags=["profile"])


@router.post(
    "/change-password",
    response_model=CurrentUserResponseDto,
    summary="自行／首次強制修改密碼（含 Session 輪換）",
)
async def change_own_password(
    payload: ChangePasswordRequestDto,
    response: Response,
    settings: Annotated[Settings, Depends(get_auth_settings)],
    auth_context: Annotated[AuthContext, Depends(get_authenticated_user_allow_password_change)],
    use_case: Annotated[ChangeOwnPasswordUseCase, Depends(get_change_own_password_use_case)],
) -> CurrentUserResponseDto:
    result = await use_case.execute(
        ChangeOwnPasswordCommand(
            auth_context=auth_context,
            current_password=payload.current_password,
            new_password=payload.new_password,
        )
    )
    set_session_cookie(response, settings=settings, session_id=result.session_id)
    return result.user


@router.patch(
    "/locale",
    response_model=UpdateLocaleResponseDto,
    summary="更新個人介面語系偏好",
)
async def update_own_locale(
    payload: UpdateLocaleRequestDto,
    auth_context: Annotated[AuthContext, Depends(get_current_user)],
    use_case: Annotated[UpdateOwnLocaleUseCase, Depends(get_update_own_locale_use_case)],
) -> UpdateLocaleResponseDto:
    return await use_case.execute(
        UpdateOwnLocaleCommand(
            auth_context=auth_context,
            locale=payload.locale,
        )
    )
