from sqlalchemy.ext.asyncio import AsyncSession

from medhub_api.common.db.unit_of_work import UnitOfWork
from medhub_api.modules.audit.dto.audit_log_dto import WriteAuditLogCommand
from medhub_api.modules.audit.services.commands.audit_command_service import AuditCommandService


class WriteAuditLogUseCase:
    """安全稽核寫入 UseCase：支援傳入 existing_session 與業務寫入共用單一交易（對齊 D-16）。"""

    def __init__(
        self,
        uow: UnitOfWork,
        audit_command_service: AuditCommandService,
    ) -> None:
        self._uow = uow
        self._audit_command_service = audit_command_service

    async def execute(
        self,
        command: WriteAuditLogCommand,
        *,
        existing_session: AsyncSession | None = None,
    ) -> None:
        # 1. 於單一交易或既有業務交易 SAVEPOINT 內寫入不可竄改安全稽核紀錄
        async with self._uow.transaction(
            clinic_id=command.clinic_id,
            existing_session=existing_session,
        ) as session:
            await self._audit_command_service.write_log(session, command)
