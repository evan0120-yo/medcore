from typing import Annotated, cast

from fastapi import Depends, Request
from redis.asyncio import Redis

from medhub_api.common.config import Settings
from medhub_api.common.db.unit_of_work import UnitOfWork
from medhub_api.common.security.credential_hasher import CredentialHasher
from medhub_api.common.security.password_hasher import PasswordHasher
from medhub_api.modules.audit.dependencies import get_write_audit_log_use_case
from medhub_api.modules.audit.use_cases.commands.write_audit_log_use_case import (
    WriteAuditLogUseCase,
)
from medhub_api.modules.auth.repositories.redis_session_repository import RedisSessionRepository
from medhub_api.modules.auth.services.commands.session_command_service import SessionCommandService
from medhub_api.modules.auth.services.queries.session_query_service import SessionQueryService
from medhub_api.modules.auth.use_cases.commands.change_own_password_use_case import (
    ChangeOwnPasswordUseCase,
)
from medhub_api.modules.auth.use_cases.commands.create_session_use_case import CreateSessionUseCase
from medhub_api.modules.auth.use_cases.commands.login_with_badge_use_case import (
    LoginWithBadgeUseCase,
)
from medhub_api.modules.auth.use_cases.commands.login_with_password_use_case import (
    LoginWithPasswordUseCase,
)
from medhub_api.modules.auth.use_cases.commands.logout_all_devices_use_case import (
    LogoutAllDevicesUseCase,
)
from medhub_api.modules.auth.use_cases.commands.logout_use_case import LogoutUseCase
from medhub_api.modules.auth.use_cases.commands.revoke_all_user_sessions_use_case import (
    RevokeAllUserSessionsUseCase,
)
from medhub_api.modules.auth.use_cases.commands.update_own_locale_use_case import (
    UpdateOwnLocaleUseCase,
)
from medhub_api.modules.auth.use_cases.queries.get_current_user_profile_query_use_case import (
    GetCurrentUserProfileQueryUseCase,
)
from medhub_api.modules.auth.use_cases.queries.get_login_options_query_use_case import (
    GetLoginOptionsQueryUseCase,
)
from medhub_api.modules.clinic.dependencies import get_clinic_query_service
from medhub_api.modules.clinic.services.queries.clinic_query_service import ClinicQueryService
from medhub_api.modules.staff.dependencies import (
    get_staff_query_service,
    get_update_user_locale_use_case,
    get_update_user_password_use_case,
)
from medhub_api.modules.staff.services.queries.staff_query_service import StaffQueryService
from medhub_api.modules.staff.use_cases.commands.update_user_locale_use_case import (
    UpdateUserLocaleUseCase,
)
from medhub_api.modules.staff.use_cases.commands.update_user_password_use_case import (
    UpdateUserPasswordUseCase,
)


def get_auth_settings(request: Request) -> Settings:
    return cast(Settings, request.app.state.settings)


def _get_uow(request: Request) -> UnitOfWork:
    return cast(UnitOfWork, request.app.state.uow)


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
    return RevokeAllUserSessionsUseCase(session_command_service=session_command_service)


def get_login_options_query_use_case(
    clinic_query_service: Annotated[ClinicQueryService, Depends(get_clinic_query_service)],
) -> GetLoginOptionsQueryUseCase:
    return GetLoginOptionsQueryUseCase(clinic_query_service=clinic_query_service)


def get_current_user_profile_query_use_case(
    clinic_query_service: Annotated[ClinicQueryService, Depends(get_clinic_query_service)],
    staff_query_service: Annotated[StaffQueryService, Depends(get_staff_query_service)],
) -> GetCurrentUserProfileQueryUseCase:
    return GetCurrentUserProfileQueryUseCase(
        clinic_query_service=clinic_query_service,
        staff_query_service=staff_query_service,
    )


def get_login_with_password_use_case(
    uow: Annotated[UnitOfWork, Depends(_get_uow)],
    clinic_query_service: Annotated[ClinicQueryService, Depends(get_clinic_query_service)],
    staff_query_service: Annotated[StaffQueryService, Depends(get_staff_query_service)],
    password_hasher: Annotated[PasswordHasher, Depends(get_password_hasher)],
    session_command_service: Annotated[SessionCommandService, Depends(get_session_command_service)],
    write_audit_log_use_case: Annotated[
        WriteAuditLogUseCase, Depends(get_write_audit_log_use_case)
    ],
    get_current_user_profile_use_case: Annotated[
        GetCurrentUserProfileQueryUseCase,
        Depends(get_current_user_profile_query_use_case),
    ],
) -> LoginWithPasswordUseCase:
    return LoginWithPasswordUseCase(
        uow=uow,
        clinic_query_service=clinic_query_service,
        staff_query_service=staff_query_service,
        password_hasher=password_hasher,
        session_command_service=session_command_service,
        write_audit_log_use_case=write_audit_log_use_case,
        get_current_user_profile_use_case=get_current_user_profile_use_case,
    )


def get_login_with_badge_use_case(
    uow: Annotated[UnitOfWork, Depends(_get_uow)],
    clinic_query_service: Annotated[ClinicQueryService, Depends(get_clinic_query_service)],
    staff_query_service: Annotated[StaffQueryService, Depends(get_staff_query_service)],
    credential_hasher: Annotated[CredentialHasher, Depends(get_credential_hasher)],
    session_command_service: Annotated[SessionCommandService, Depends(get_session_command_service)],
    write_audit_log_use_case: Annotated[
        WriteAuditLogUseCase, Depends(get_write_audit_log_use_case)
    ],
    get_current_user_profile_use_case: Annotated[
        GetCurrentUserProfileQueryUseCase,
        Depends(get_current_user_profile_query_use_case),
    ],
) -> LoginWithBadgeUseCase:
    return LoginWithBadgeUseCase(
        uow=uow,
        clinic_query_service=clinic_query_service,
        staff_query_service=staff_query_service,
        credential_hasher=credential_hasher,
        session_command_service=session_command_service,
        write_audit_log_use_case=write_audit_log_use_case,
        get_current_user_profile_use_case=get_current_user_profile_use_case,
    )


def get_logout_use_case(
    session_command_service: Annotated[SessionCommandService, Depends(get_session_command_service)],
    write_audit_log_use_case: Annotated[
        WriteAuditLogUseCase, Depends(get_write_audit_log_use_case)
    ],
) -> LogoutUseCase:
    return LogoutUseCase(
        session_command_service=session_command_service,
        write_audit_log_use_case=write_audit_log_use_case,
    )


def get_logout_all_devices_use_case(
    revoke_all_user_sessions_use_case: Annotated[
        RevokeAllUserSessionsUseCase,
        Depends(get_revoke_all_user_sessions_use_case),
    ],
    write_audit_log_use_case: Annotated[
        WriteAuditLogUseCase, Depends(get_write_audit_log_use_case)
    ],
) -> LogoutAllDevicesUseCase:
    return LogoutAllDevicesUseCase(
        revoke_all_user_sessions_use_case=revoke_all_user_sessions_use_case,
        write_audit_log_use_case=write_audit_log_use_case,
    )


def get_change_own_password_use_case(
    uow: Annotated[UnitOfWork, Depends(_get_uow)],
    staff_query_service: Annotated[StaffQueryService, Depends(get_staff_query_service)],
    password_hasher: Annotated[PasswordHasher, Depends(get_password_hasher)],
    update_user_password_use_case: Annotated[
        UpdateUserPasswordUseCase, Depends(get_update_user_password_use_case)
    ],
    write_audit_log_use_case: Annotated[
        WriteAuditLogUseCase, Depends(get_write_audit_log_use_case)
    ],
    revoke_all_user_sessions_use_case: Annotated[
        RevokeAllUserSessionsUseCase,
        Depends(get_revoke_all_user_sessions_use_case),
    ],
    session_command_service: Annotated[SessionCommandService, Depends(get_session_command_service)],
    get_current_user_profile_use_case: Annotated[
        GetCurrentUserProfileQueryUseCase,
        Depends(get_current_user_profile_query_use_case),
    ],
) -> ChangeOwnPasswordUseCase:
    return ChangeOwnPasswordUseCase(
        uow=uow,
        staff_query_service=staff_query_service,
        password_hasher=password_hasher,
        update_user_password_use_case=update_user_password_use_case,
        write_audit_log_use_case=write_audit_log_use_case,
        revoke_all_user_sessions_use_case=revoke_all_user_sessions_use_case,
        session_command_service=session_command_service,
        get_current_user_profile_use_case=get_current_user_profile_use_case,
    )


def get_update_own_locale_use_case(
    uow: Annotated[UnitOfWork, Depends(_get_uow)],
    update_user_locale_use_case: Annotated[
        UpdateUserLocaleUseCase, Depends(get_update_user_locale_use_case)
    ],
    write_audit_log_use_case: Annotated[
        WriteAuditLogUseCase, Depends(get_write_audit_log_use_case)
    ],
) -> UpdateOwnLocaleUseCase:
    return UpdateOwnLocaleUseCase(
        uow=uow,
        update_user_locale_use_case=update_user_locale_use_case,
        write_audit_log_use_case=write_audit_log_use_case,
    )
