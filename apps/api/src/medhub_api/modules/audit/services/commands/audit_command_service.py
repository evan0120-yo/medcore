from sqlalchemy.ext.asyncio import AsyncSession

from medhub_api.common.middleware.trace_id import generate_trace_id, get_trace_id
from medhub_api.modules.audit.dto.audit_log_dto import WriteAuditLogCommand
from medhub_api.modules.audit.repositories.audit_repository import AuditRepository


class AuditCommandService:
    """安全稽核寫入服務：自動綁定請求 Trace ID 並僅執行 INSERT（對齊 D-16）。"""

    def __init__(self, audit_repository: AuditRepository) -> None:
        self._audit_repository = audit_repository

    async def write_log(
        self,
        session: AsyncSession,
        command: WriteAuditLogCommand,
    ) -> None:
        resolved_trace_id = command.trace_id or get_trace_id() or generate_trace_id()
        await self._audit_repository.insert(
            session,
            clinic_id=command.clinic_id,
            actor_user_id=command.actor_user_id,
            actor_scope=command.actor_scope,
            actor_name_snapshot=command.actor_name_snapshot,
            event_type=command.event_type,
            target_type=command.target_type,
            target_id=command.target_id,
            target_is_clinic_owner=command.target_is_clinic_owner,
            before_data=command.before_data,
            after_data=command.after_data,
            metadata=dict(command.metadata),
            trace_id=resolved_trace_id,
        )
