from typing import Annotated, cast

from fastapi import Depends, Request

from medhub_api.common.db.unit_of_work import UnitOfWork
from medhub_api.modules.audit.repositories.audit_repository import AuditRepository
from medhub_api.modules.audit.services.commands.audit_command_service import AuditCommandService
from medhub_api.modules.audit.services.queries.audit_query_service import AuditQueryService
from medhub_api.modules.audit.use_cases.commands.write_audit_log_use_case import (
    WriteAuditLogUseCase,
)
from medhub_api.modules.audit.use_cases.queries.list_audit_logs_query_use_case import (
    ListAuditLogsQueryUseCase,
)


def _get_uow(request: Request) -> UnitOfWork:
    return cast(UnitOfWork, request.app.state.uow)


def get_audit_repository() -> AuditRepository:
    return AuditRepository()


def get_audit_command_service(
    audit_repository: Annotated[AuditRepository, Depends(get_audit_repository)],
) -> AuditCommandService:
    return AuditCommandService(audit_repository=audit_repository)


def get_audit_query_service(
    uow: Annotated[UnitOfWork, Depends(_get_uow)],
    audit_repository: Annotated[AuditRepository, Depends(get_audit_repository)],
) -> AuditQueryService:
    return AuditQueryService(uow=uow, audit_repository=audit_repository)


def get_write_audit_log_use_case(
    uow: Annotated[UnitOfWork, Depends(_get_uow)],
    audit_command_service: Annotated[AuditCommandService, Depends(get_audit_command_service)],
) -> WriteAuditLogUseCase:
    return WriteAuditLogUseCase(uow=uow, audit_command_service=audit_command_service)


def get_list_audit_logs_query_use_case(
    audit_query_service: Annotated[AuditQueryService, Depends(get_audit_query_service)],
) -> ListAuditLogsQueryUseCase:
    return ListAuditLogsQueryUseCase(audit_query_service=audit_query_service)
