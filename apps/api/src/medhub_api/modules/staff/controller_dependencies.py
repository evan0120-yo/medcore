from typing import Annotated, cast

from fastapi import Depends, Request

from medhub_api.common.db.unit_of_work import UnitOfWork
from medhub_api.common.security.credential_hasher import CredentialHasher
from medhub_api.common.security.password_hasher import PasswordHasher
from medhub_api.modules.audit.dependencies import get_write_audit_log_use_case
from medhub_api.modules.audit.use_cases.commands.write_audit_log_use_case import (
    WriteAuditLogUseCase,
)
from medhub_api.modules.auth.session_dependencies import (
    get_credential_hasher,
    get_password_hasher,
    get_revoke_all_user_sessions_use_case,
)
from medhub_api.modules.auth.use_cases.commands.revoke_all_user_sessions_use_case import (
    RevokeAllUserSessionsUseCase,
)
from medhub_api.modules.clinic.dependencies import (
    get_clinic_query_service,
    get_lock_clinic_use_case,
)
from medhub_api.modules.clinic.services.queries.clinic_query_service import ClinicQueryService
from medhub_api.modules.clinic.use_cases.commands.lock_clinic_use_case import LockClinicUseCase
from medhub_api.modules.staff.dependencies import (
    get_staff_command_service,
    get_staff_query_service,
)
from medhub_api.modules.staff.services.commands.staff_command_service import StaffCommandService
from medhub_api.modules.staff.services.queries.staff_query_service import StaffQueryService
from medhub_api.modules.staff.use_cases.commands.bind_or_replace_staff_badge_use_case import (
    BindOrReplaceStaffBadgeUseCase,
)
from medhub_api.modules.staff.use_cases.commands.create_staff_use_case import CreateStaffUseCase
from medhub_api.modules.staff.use_cases.commands.deactivate_staff_use_case import (
    DeactivateStaffUseCase,
)
from medhub_api.modules.staff.use_cases.commands.reactivate_staff_use_case import (
    ReactivateStaffUseCase,
)
from medhub_api.modules.staff.use_cases.commands.reset_staff_password_use_case import (
    ResetStaffPasswordUseCase,
)
from medhub_api.modules.staff.use_cases.commands.unbind_staff_badge_use_case import (
    UnbindStaffBadgeUseCase,
)
from medhub_api.modules.staff.use_cases.commands.update_staff_use_case import UpdateStaffUseCase
from medhub_api.modules.staff.use_cases.queries.get_permission_catalog_query_use_case import (
    GetPermissionCatalogQueryUseCase,
)
from medhub_api.modules.staff.use_cases.queries.get_staff_detail_query_use_case import (
    GetStaffDetailQueryUseCase,
)
from medhub_api.modules.staff.use_cases.queries.list_staff_query_use_case import (
    ListStaffQueryUseCase,
)


def _get_uow(request: Request) -> UnitOfWork:
    return cast(UnitOfWork, request.app.state.uow)


def get_permission_catalog_query_use_case(
    staff_query_service: Annotated[StaffQueryService, Depends(get_staff_query_service)],
) -> GetPermissionCatalogQueryUseCase:
    return GetPermissionCatalogQueryUseCase(staff_query_service=staff_query_service)


def get_list_staff_query_use_case(
    staff_query_service: Annotated[StaffQueryService, Depends(get_staff_query_service)],
) -> ListStaffQueryUseCase:
    return ListStaffQueryUseCase(staff_query_service=staff_query_service)


def get_staff_detail_query_use_case(
    staff_query_service: Annotated[StaffQueryService, Depends(get_staff_query_service)],
) -> GetStaffDetailQueryUseCase:
    return GetStaffDetailQueryUseCase(staff_query_service=staff_query_service)


def get_create_staff_use_case(
    uow: Annotated[UnitOfWork, Depends(_get_uow)],
    clinic_query_service: Annotated[ClinicQueryService, Depends(get_clinic_query_service)],
    staff_command_service: Annotated[StaffCommandService, Depends(get_staff_command_service)],
    password_hasher: Annotated[PasswordHasher, Depends(get_password_hasher)],
    credential_hasher: Annotated[CredentialHasher, Depends(get_credential_hasher)],
    write_audit_log_use_case: Annotated[
        WriteAuditLogUseCase, Depends(get_write_audit_log_use_case)
    ],
) -> CreateStaffUseCase:
    return CreateStaffUseCase(
        uow=uow,
        clinic_query_service=clinic_query_service,
        staff_command_service=staff_command_service,
        password_hasher=password_hasher,
        credential_hasher=credential_hasher,
        write_audit_log_use_case=write_audit_log_use_case,
    )


def get_update_staff_use_case(
    uow: Annotated[UnitOfWork, Depends(_get_uow)],
    lock_clinic_use_case: Annotated[LockClinicUseCase, Depends(get_lock_clinic_use_case)],
    clinic_query_service: Annotated[ClinicQueryService, Depends(get_clinic_query_service)],
    staff_command_service: Annotated[StaffCommandService, Depends(get_staff_command_service)],
    write_audit_log_use_case: Annotated[
        WriteAuditLogUseCase, Depends(get_write_audit_log_use_case)
    ],
) -> UpdateStaffUseCase:
    return UpdateStaffUseCase(
        uow=uow,
        lock_clinic_use_case=lock_clinic_use_case,
        clinic_query_service=clinic_query_service,
        staff_command_service=staff_command_service,
        write_audit_log_use_case=write_audit_log_use_case,
    )


def get_deactivate_staff_use_case(
    uow: Annotated[UnitOfWork, Depends(_get_uow)],
    lock_clinic_use_case: Annotated[LockClinicUseCase, Depends(get_lock_clinic_use_case)],
    staff_command_service: Annotated[StaffCommandService, Depends(get_staff_command_service)],
    write_audit_log_use_case: Annotated[
        WriteAuditLogUseCase, Depends(get_write_audit_log_use_case)
    ],
    revoke_all_user_sessions_use_case: Annotated[
        RevokeAllUserSessionsUseCase, Depends(get_revoke_all_user_sessions_use_case)
    ],
) -> DeactivateStaffUseCase:
    return DeactivateStaffUseCase(
        uow=uow,
        lock_clinic_use_case=lock_clinic_use_case,
        staff_command_service=staff_command_service,
        write_audit_log_use_case=write_audit_log_use_case,
        revoke_all_user_sessions_use_case=revoke_all_user_sessions_use_case,
    )


def get_reactivate_staff_use_case(
    uow: Annotated[UnitOfWork, Depends(_get_uow)],
    staff_command_service: Annotated[StaffCommandService, Depends(get_staff_command_service)],
    write_audit_log_use_case: Annotated[
        WriteAuditLogUseCase, Depends(get_write_audit_log_use_case)
    ],
) -> ReactivateStaffUseCase:
    return ReactivateStaffUseCase(
        uow=uow,
        staff_command_service=staff_command_service,
        write_audit_log_use_case=write_audit_log_use_case,
    )


def get_reset_staff_password_use_case(
    uow: Annotated[UnitOfWork, Depends(_get_uow)],
    staff_command_service: Annotated[StaffCommandService, Depends(get_staff_command_service)],
    password_hasher: Annotated[PasswordHasher, Depends(get_password_hasher)],
    write_audit_log_use_case: Annotated[
        WriteAuditLogUseCase, Depends(get_write_audit_log_use_case)
    ],
    revoke_all_user_sessions_use_case: Annotated[
        RevokeAllUserSessionsUseCase, Depends(get_revoke_all_user_sessions_use_case)
    ],
) -> ResetStaffPasswordUseCase:
    return ResetStaffPasswordUseCase(
        uow=uow,
        staff_command_service=staff_command_service,
        password_hasher=password_hasher,
        write_audit_log_use_case=write_audit_log_use_case,
        revoke_all_user_sessions_use_case=revoke_all_user_sessions_use_case,
    )


def get_bind_or_replace_staff_badge_use_case(
    uow: Annotated[UnitOfWork, Depends(_get_uow)],
    staff_command_service: Annotated[StaffCommandService, Depends(get_staff_command_service)],
    credential_hasher: Annotated[CredentialHasher, Depends(get_credential_hasher)],
    write_audit_log_use_case: Annotated[
        WriteAuditLogUseCase, Depends(get_write_audit_log_use_case)
    ],
) -> BindOrReplaceStaffBadgeUseCase:
    return BindOrReplaceStaffBadgeUseCase(
        uow=uow,
        staff_command_service=staff_command_service,
        credential_hasher=credential_hasher,
        write_audit_log_use_case=write_audit_log_use_case,
    )


def get_unbind_staff_badge_use_case(
    uow: Annotated[UnitOfWork, Depends(_get_uow)],
    lock_clinic_use_case: Annotated[LockClinicUseCase, Depends(get_lock_clinic_use_case)],
    staff_command_service: Annotated[StaffCommandService, Depends(get_staff_command_service)],
    write_audit_log_use_case: Annotated[
        WriteAuditLogUseCase, Depends(get_write_audit_log_use_case)
    ],
) -> UnbindStaffBadgeUseCase:
    return UnbindStaffBadgeUseCase(
        uow=uow,
        lock_clinic_use_case=lock_clinic_use_case,
        staff_command_service=staff_command_service,
        write_audit_log_use_case=write_audit_log_use_case,
    )
