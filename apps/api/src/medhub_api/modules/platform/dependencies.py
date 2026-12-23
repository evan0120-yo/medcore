from typing import Annotated, cast

from fastapi import Depends, Request

from medhub_api.common.config import Settings
from medhub_api.common.db.unit_of_work import UnitOfWork
from medhub_api.common.security.password_hasher import PasswordHasher
from medhub_api.modules.audit.dependencies import get_write_audit_log_use_case
from medhub_api.modules.audit.use_cases.commands.write_audit_log_use_case import (
    WriteAuditLogUseCase,
)
from medhub_api.modules.auth.dependencies import (
    get_create_session_use_case,
    get_current_user_profile_query_use_case,
    get_password_hasher,
    get_revoke_all_user_sessions_use_case,
)
from medhub_api.modules.auth.use_cases.commands.create_session_use_case import CreateSessionUseCase
from medhub_api.modules.auth.use_cases.commands.revoke_all_user_sessions_use_case import (
    RevokeAllUserSessionsUseCase,
)
from medhub_api.modules.auth.use_cases.queries.get_current_user_profile_query_use_case import (
    GetCurrentUserProfileQueryUseCase,
)
from medhub_api.modules.clinic.dependencies import get_clinic_query_service
from medhub_api.modules.clinic.services.queries.clinic_query_service import ClinicQueryService
from medhub_api.modules.platform.services.commands.platform_command_service import (
    PlatformCommandService,
)
from medhub_api.modules.platform.services.queries.platform_query_service import PlatformQueryService
from medhub_api.modules.platform.use_cases.commands.platform_create_clinic_owner_use_case import (
    PlatformCreateClinicOwnerUseCase,
)
from medhub_api.modules.platform.use_cases.commands.platform_login_use_case import (
    PlatformLoginUseCase,
)
from medhub_api.modules.platform.use_cases.commands.platform_rescue_clinic_owner_use_case import (
    PlatformRescueClinicOwnerUseCase,
)
from medhub_api.modules.platform.use_cases.queries.platform_list_clinic_owners_query_use_case import (
    PlatformListClinicOwnersQueryUseCase,
)
from medhub_api.modules.staff.dependencies import (
    get_create_clinic_owner_use_case,
    get_reset_owner_password_for_rescue_use_case,
    get_staff_query_service,
)
from medhub_api.modules.staff.services.queries.staff_query_service import StaffQueryService
from medhub_api.modules.staff.use_cases.commands.create_clinic_owner_use_case import (
    CreateClinicOwnerUseCase,
)
from medhub_api.modules.staff.use_cases.commands.reset_owner_password_for_rescue_use_case import (
    ResetOwnerPasswordForRescueUseCase,
)


def get_platform_settings(request: Request) -> Settings:
    return cast(Settings, request.app.state.settings)


def _get_uow(request: Request) -> UnitOfWork:
    return cast(UnitOfWork, request.app.state.uow)


def get_platform_query_service() -> PlatformQueryService:
    return PlatformQueryService()


def get_platform_command_service(
    settings: Annotated[Settings, Depends(get_platform_settings)],
) -> PlatformCommandService:
    return PlatformCommandService(settings=settings)


def get_platform_login_use_case(
    uow: Annotated[UnitOfWork, Depends(_get_uow)],
    staff_query_service: Annotated[StaffQueryService, Depends(get_staff_query_service)],
    password_hasher: Annotated[PasswordHasher, Depends(get_password_hasher)],
    create_session_use_case: Annotated[CreateSessionUseCase, Depends(get_create_session_use_case)],
    write_audit_log_use_case: Annotated[
        WriteAuditLogUseCase, Depends(get_write_audit_log_use_case)
    ],
    get_current_user_profile_use_case: Annotated[
        GetCurrentUserProfileQueryUseCase,
        Depends(get_current_user_profile_query_use_case),
    ],
) -> PlatformLoginUseCase:
    return PlatformLoginUseCase(
        uow=uow,
        staff_query_service=staff_query_service,
        password_hasher=password_hasher,
        create_session_use_case=create_session_use_case,
        write_audit_log_use_case=write_audit_log_use_case,
        get_current_user_profile_use_case=get_current_user_profile_use_case,
    )


def get_platform_list_clinic_owners_query_use_case(
    clinic_query_service: Annotated[ClinicQueryService, Depends(get_clinic_query_service)],
    staff_query_service: Annotated[StaffQueryService, Depends(get_staff_query_service)],
    platform_query_service: Annotated[PlatformQueryService, Depends(get_platform_query_service)],
) -> PlatformListClinicOwnersQueryUseCase:
    return PlatformListClinicOwnersQueryUseCase(
        clinic_query_service=clinic_query_service,
        staff_query_service=staff_query_service,
        platform_query_service=platform_query_service,
    )


def get_platform_create_clinic_owner_use_case(
    uow: Annotated[UnitOfWork, Depends(_get_uow)],
    clinic_query_service: Annotated[ClinicQueryService, Depends(get_clinic_query_service)],
    password_hasher: Annotated[PasswordHasher, Depends(get_password_hasher)],
    platform_command_service: Annotated[
        PlatformCommandService, Depends(get_platform_command_service)
    ],
    create_clinic_owner_use_case: Annotated[
        CreateClinicOwnerUseCase, Depends(get_create_clinic_owner_use_case)
    ],
    write_audit_log_use_case: Annotated[
        WriteAuditLogUseCase, Depends(get_write_audit_log_use_case)
    ],
) -> PlatformCreateClinicOwnerUseCase:
    return PlatformCreateClinicOwnerUseCase(
        uow=uow,
        clinic_query_service=clinic_query_service,
        password_hasher=password_hasher,
        platform_command_service=platform_command_service,
        create_clinic_owner_use_case=create_clinic_owner_use_case,
        write_audit_log_use_case=write_audit_log_use_case,
    )


def get_platform_rescue_clinic_owner_use_case(
    uow: Annotated[UnitOfWork, Depends(_get_uow)],
    clinic_query_service: Annotated[ClinicQueryService, Depends(get_clinic_query_service)],
    staff_query_service: Annotated[StaffQueryService, Depends(get_staff_query_service)],
    password_hasher: Annotated[PasswordHasher, Depends(get_password_hasher)],
    platform_command_service: Annotated[
        PlatformCommandService, Depends(get_platform_command_service)
    ],
    reset_owner_password_for_rescue_use_case: Annotated[
        ResetOwnerPasswordForRescueUseCase,
        Depends(get_reset_owner_password_for_rescue_use_case),
    ],
    write_audit_log_use_case: Annotated[
        WriteAuditLogUseCase, Depends(get_write_audit_log_use_case)
    ],
    revoke_all_user_sessions_use_case: Annotated[
        RevokeAllUserSessionsUseCase,
        Depends(get_revoke_all_user_sessions_use_case),
    ],
) -> PlatformRescueClinicOwnerUseCase:
    return PlatformRescueClinicOwnerUseCase(
        uow=uow,
        clinic_query_service=clinic_query_service,
        staff_query_service=staff_query_service,
        password_hasher=password_hasher,
        platform_command_service=platform_command_service,
        reset_owner_password_for_rescue_use_case=reset_owner_password_for_rescue_use_case,
        write_audit_log_use_case=write_audit_log_use_case,
        revoke_all_user_sessions_use_case=revoke_all_user_sessions_use_case,
    )
