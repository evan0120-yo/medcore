from collections.abc import Awaitable, Callable
from typing import Annotated, cast

from fastapi import Depends, Request
from redis.asyncio import Redis

from medhub_api.common.config import Settings
from medhub_api.common.enums.account_scope import AccountScope
from medhub_api.common.enums.error_code import ErrorCode
from medhub_api.common.exceptions.business_exception import BusinessException
from medhub_api.common.security.auth_context import AuthContext
from medhub_api.common.security.permissions import Permission
from medhub_api.modules.auth.repositories.redis_session_repository import RedisSessionRepository
from medhub_api.modules.auth.services.commands.session_command_service import SessionCommandService
from medhub_api.modules.auth.services.queries.session_query_service import SessionQueryService
from medhub_api.modules.auth.use_cases.queries.verify_session_query_use_case import (
    VerifySessionQueryUseCase,
)
from medhub_api.modules.staff.dependencies import get_staff_query_service
from medhub_api.modules.staff.services.queries.staff_query_service import StaffQueryService


def _get_verify_session_use_case(
    request: Request,
    staff_query_service: Annotated[StaffQueryService, Depends(get_staff_query_service)],
) -> VerifySessionQueryUseCase:
    """獨立組裝認證守門 UseCase，嚴格零依賴 audit 與 platform 以避免循環匯入（對齊 D-01）。"""
    settings = cast(Settings, request.app.state.settings)
    redis_client = cast(Redis, request.app.state.redis)
    session_repo = RedisSessionRepository(redis_client=redis_client)
    return VerifySessionQueryUseCase(
        session_query_service=SessionQueryService(session_repository=session_repo),
        session_command_service=SessionCommandService(
            settings=settings,
            session_repository=session_repo,
        ),
        staff_query_service=staff_query_service,
    )


async def get_authenticated_user_allow_password_change(
    request: Request,
    verify_use_case: Annotated[VerifySessionQueryUseCase, Depends(_get_verify_session_use_case)],
) -> AuthContext:
    """白名單認證守門：僅供 /auth/me、/me/change-password、/auth/logout、/auth/logout-all 使用（對齊 D-14）。"""
    settings = cast(Settings, request.app.state.settings)
    session_id = request.cookies.get(settings.session_cookie_name)
    return await verify_use_case.execute(session_id)


async def get_current_user(
    auth_context: Annotated[AuthContext, Depends(get_authenticated_user_allow_password_change)],
) -> AuthContext:
    """標準認證守門（預設拒絕未完成首次改密者，落實 E12 白名單鎖門，對齊 D-14）。"""
    if auth_context.must_change_password:
        raise BusinessException(
            code=ErrorCode.PASSWORD_CHANGE_REQUIRED,
            message_key="errors.auth.passwordChangeRequired",
            status_code=403,
        )
    return auth_context


def require_account_scope(
    expected_scope: AccountScope,
    *,
    allow_password_change_required: bool = False,
) -> Callable[..., Awaitable[AuthContext]]:
    """建立帳號層級（PLATFORM / CLINIC）隔離守門 Dependency。"""
    base_dep = (
        get_authenticated_user_allow_password_change
        if allow_password_change_required
        else get_current_user
    )

    async def _guard(
        auth_context: Annotated[AuthContext, Depends(base_dep)],
    ) -> AuthContext:
        if auth_context.account_scope != expected_scope:
            raise BusinessException(
                code=ErrorCode.FORBIDDEN,
                message_key="errors.auth.forbidden",
                status_code=403,
            )
        return auth_context

    return _guard


def require_permissions(
    *required_permissions: Permission,
    expected_scope: AccountScope | None = None,
    require_all: bool = True,
) -> Callable[..., Awaitable[AuthContext]]:
    """建立第一層登入者語意化能力守門 Dependency（對齊 01_02/D-06）。"""
    required_set = frozenset(required_permissions)

    async def _guard(
        auth_context: Annotated[AuthContext, Depends(get_current_user)],
    ) -> AuthContext:
        if expected_scope is not None and auth_context.account_scope != expected_scope:
            raise BusinessException(
                code=ErrorCode.FORBIDDEN,
                message_key="errors.auth.forbidden",
                status_code=403,
            )

        if required_set:
            if require_all:
                has_access = required_set.issubset(auth_context.permissions)
            else:
                has_access = bool(required_set.intersection(auth_context.permissions))
            if not has_access:
                raise BusinessException(
                    code=ErrorCode.FORBIDDEN,
                    message_key="errors.auth.forbidden",
                    status_code=403,
                )

        return auth_context

    return _guard
