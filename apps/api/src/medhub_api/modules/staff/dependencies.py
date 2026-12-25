from typing import Annotated, cast

from fastapi import Depends, Request

from medhub_api.common.db.unit_of_work import UnitOfWork
from medhub_api.modules.staff.repositories.user_credential_repository import (
    UserCredentialRepository,
)
from medhub_api.modules.staff.repositories.user_permission_override_repository import (
    UserPermissionOverrideRepository,
)
from medhub_api.modules.staff.repositories.user_repository import UserRepository
from medhub_api.modules.staff.repositories.user_role_repository import UserRoleRepository
from medhub_api.modules.staff.services.commands.staff_command_service import StaffCommandService
from medhub_api.modules.staff.services.queries.staff_query_service import StaffQueryService
from medhub_api.modules.staff.use_cases.commands.create_clinic_owner_use_case import (
    CreateClinicOwnerUseCase,
)
from medhub_api.modules.staff.use_cases.commands.reset_owner_password_for_rescue_use_case import (
    ResetOwnerPasswordForRescueUseCase,
)
from medhub_api.modules.staff.use_cases.commands.update_user_locale_use_case import (
    UpdateUserLocaleUseCase,
)
from medhub_api.modules.staff.use_cases.commands.update_user_password_use_case import (
    UpdateUserPasswordUseCase,
)


def _get_uow(request: Request) -> UnitOfWork:
    return cast(UnitOfWork, request.app.state.uow)


def get_user_repository() -> UserRepository:
    return UserRepository()


def get_user_role_repository() -> UserRoleRepository:
    return UserRoleRepository()


def get_user_credential_repository() -> UserCredentialRepository:
    return UserCredentialRepository()


def get_user_permission_override_repository() -> UserPermissionOverrideRepository:
    return UserPermissionOverrideRepository()


def get_staff_query_service(
    uow: Annotated[UnitOfWork, Depends(_get_uow)],
    user_repository: Annotated[UserRepository, Depends(get_user_repository)],
    user_role_repository: Annotated[UserRoleRepository, Depends(get_user_role_repository)],
    user_credential_repository: Annotated[
        UserCredentialRepository, Depends(get_user_credential_repository)
    ],
    user_permission_override_repository: Annotated[
        UserPermissionOverrideRepository, Depends(get_user_permission_override_repository)
    ],
) -> StaffQueryService:
    """組裝 StaffQueryService（供本模組與跨 Boundary 唯讀查詢，維持零跨模組依賴）。"""
    return StaffQueryService(
        uow=uow,
        user_repository=user_repository,
        user_role_repository=user_role_repository,
        user_credential_repository=user_credential_repository,
        user_permission_override_repository=user_permission_override_repository,
    )


def get_staff_command_service(
    user_repository: Annotated[UserRepository, Depends(get_user_repository)],
    user_role_repository: Annotated[UserRoleRepository, Depends(get_user_role_repository)],
    user_credential_repository: Annotated[
        UserCredentialRepository, Depends(get_user_credential_repository)
    ],
    user_permission_override_repository: Annotated[
        UserPermissionOverrideRepository, Depends(get_user_permission_override_repository)
    ],
) -> StaffCommandService:
    return StaffCommandService(
        user_repository=user_repository,
        user_role_repository=user_role_repository,
        user_credential_repository=user_credential_repository,
        user_permission_override_repository=user_permission_override_repository,
    )


def get_create_clinic_owner_use_case(
    uow: Annotated[UnitOfWork, Depends(_get_uow)],
    staff_command_service: Annotated[StaffCommandService, Depends(get_staff_command_service)],
) -> CreateClinicOwnerUseCase:
    return CreateClinicOwnerUseCase(uow=uow, staff_command_service=staff_command_service)


def get_reset_owner_password_for_rescue_use_case(
    uow: Annotated[UnitOfWork, Depends(_get_uow)],
    staff_command_service: Annotated[StaffCommandService, Depends(get_staff_command_service)],
) -> ResetOwnerPasswordForRescueUseCase:
    return ResetOwnerPasswordForRescueUseCase(uow=uow, staff_command_service=staff_command_service)


def get_update_user_password_use_case(
    uow: Annotated[UnitOfWork, Depends(_get_uow)],
    staff_command_service: Annotated[StaffCommandService, Depends(get_staff_command_service)],
) -> UpdateUserPasswordUseCase:
    return UpdateUserPasswordUseCase(uow=uow, staff_command_service=staff_command_service)


def get_update_user_locale_use_case(
    uow: Annotated[UnitOfWork, Depends(_get_uow)],
    staff_command_service: Annotated[StaffCommandService, Depends(get_staff_command_service)],
) -> UpdateUserLocaleUseCase:
    return UpdateUserLocaleUseCase(uow=uow, staff_command_service=staff_command_service)
