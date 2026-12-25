from typing import Annotated, cast

from fastapi import Depends, Request

from medhub_api.common.db.unit_of_work import UnitOfWork
from medhub_api.modules.clinic.repositories.clinic_field_setting_repository import (
    ClinicFieldSettingRepository,
)
from medhub_api.modules.clinic.repositories.clinic_repository import ClinicRepository
from medhub_api.modules.clinic.services.commands.clinic_command_service import ClinicCommandService
from medhub_api.modules.clinic.services.queries.clinic_query_service import ClinicQueryService
from medhub_api.modules.clinic.use_cases.commands.lock_clinic_use_case import LockClinicUseCase


def _get_uow(request: Request) -> UnitOfWork:
    return cast(UnitOfWork, request.app.state.uow)


def get_clinic_repository() -> ClinicRepository:
    """組裝 ClinicRepository（零跨模組依賴）。"""
    return ClinicRepository()


def get_clinic_field_setting_repository() -> ClinicFieldSettingRepository:
    """組裝 ClinicFieldSettingRepository（零跨模組依賴）。"""
    return ClinicFieldSettingRepository()


def get_clinic_query_service(
    uow: Annotated[UnitOfWork, Depends(_get_uow)],
    clinic_repository: Annotated[ClinicRepository, Depends(get_clinic_repository)],
    clinic_field_setting_repository: Annotated[
        ClinicFieldSettingRepository, Depends(get_clinic_field_setting_repository)
    ],
) -> ClinicQueryService:
    """組裝 ClinicQueryService（供本模組與跨 Boundary 唯讀依賴，零循環匯入）。"""
    return ClinicQueryService(
        uow=uow,
        clinic_repository=clinic_repository,
        clinic_field_setting_repository=clinic_field_setting_repository,
    )


def get_clinic_command_service(
    clinic_repository: Annotated[ClinicRepository, Depends(get_clinic_repository)],
    clinic_field_setting_repository: Annotated[
        ClinicFieldSettingRepository, Depends(get_clinic_field_setting_repository)
    ],
) -> ClinicCommandService:
    """組裝 ClinicCommandService（僅供本模組 UseCase 依賴）。"""
    return ClinicCommandService(
        clinic_repository=clinic_repository,
        clinic_field_setting_repository=clinic_field_setting_repository,
    )


def get_lock_clinic_use_case(
    clinic_command_service: Annotated[ClinicCommandService, Depends(get_clinic_command_service)],
) -> LockClinicUseCase:
    """組裝跨 Boundary 專用 LockClinicUseCase（零跨模組依賴，對齊 01_03/D-03）。"""
    return LockClinicUseCase(clinic_command_service=clinic_command_service)
