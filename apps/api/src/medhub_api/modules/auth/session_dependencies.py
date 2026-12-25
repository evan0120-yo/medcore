from typing import Annotated, cast

from fastapi import Depends, Request
from redis.asyncio import Redis

from medhub_api.common.config import Settings
from medhub_api.common.security.credential_hasher import CredentialHasher
from medhub_api.common.security.password_hasher import PasswordHasher
from medhub_api.modules.auth.repositories.redis_session_repository import RedisSessionRepository
from medhub_api.modules.auth.services.commands.session_command_service import SessionCommandService
from medhub_api.modules.auth.services.queries.session_query_service import SessionQueryService
from medhub_api.modules.auth.use_cases.commands.create_session_use_case import CreateSessionUseCase
from medhub_api.modules.auth.use_cases.commands.revoke_all_user_sessions_use_case import (
    RevokeAllUserSessionsUseCase,
)


def get_auth_settings(request: Request) -> Settings:
    return cast(Settings, request.app.state.settings)


def _get_redis(request: Request) -> Redis:
    return cast(Redis, request.app.state.redis)


def get_password_hasher() -> PasswordHasher:
    return PasswordHasher()


def get_credential_hasher(
    settings: Annotated[Settings, Depends(get_auth_settings)],
) -> CredentialHasher:
    return CredentialHasher(secret=settings.credential_hash_secret)


def get_redis_session_repository(
    redis_client: Annotated[Redis, Depends(_get_redis)],
) -> RedisSessionRepository:
    return RedisSessionRepository(redis_client=redis_client)


def get_session_query_service(
    session_repository: Annotated[RedisSessionRepository, Depends(get_redis_session_repository)],
) -> SessionQueryService:
    return SessionQueryService(session_repository=session_repository)


def get_session_command_service(
    settings: Annotated[Settings, Depends(get_auth_settings)],
    session_repository: Annotated[RedisSessionRepository, Depends(get_redis_session_repository)],
) -> SessionCommandService:
    return SessionCommandService(settings=settings, session_repository=session_repository)


def get_create_session_use_case(
    session_command_service: Annotated[SessionCommandService, Depends(get_session_command_service)],
) -> CreateSessionUseCase:
    return CreateSessionUseCase(session_command_service=session_command_service)


def get_revoke_all_user_sessions_use_case(
    session_command_service: Annotated[SessionCommandService, Depends(get_session_command_service)],
) -> RevokeAllUserSessionsUseCase:
    """零跨模組依賴之全裝置 Session 撤銷 Provider（供 auth、platform、staff 安全共用，對齊 01_03/D-03）。"""
    return RevokeAllUserSessionsUseCase(session_command_service=session_command_service)
