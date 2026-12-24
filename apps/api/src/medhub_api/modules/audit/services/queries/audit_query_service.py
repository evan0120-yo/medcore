from medhub_api.common.db.unit_of_work import UnitOfWork
from medhub_api.modules.audit.dto.audit_log_dto import (
    AuditLogItemDto,
    AuditLogListResponseDto,
    ListAuditLogsQuery,
)
from medhub_api.modules.audit.enums.audit_event_type import AuditActorScope, AuditEventType
from medhub_api.modules.audit.repositories.audit_repository import AuditRepository


class AuditQueryService:
    """安全稽核唯讀查詢服務（對齊 D-16、D-31）。"""

    def __init__(self, uow: UnitOfWork, audit_repository: AuditRepository) -> None:
        self._uow = uow
        self._audit_repository = audit_repository

    async def list_audit_logs(self, query: ListAuditLogsQuery) -> AuditLogListResponseDto:
        async with self._uow.read_session(clinic_id=query.clinic_id) as session:
            records, total = await self._audit_repository.list_paginated(
                session,
                clinic_id=query.clinic_id,
                include_platform_and_owner_events=query.include_platform_and_owner_events,
                from_at=query.from_at,
                to_at=query.to_at,
                actor_user_id=query.actor_user_id,
                event_type=query.event_type,
                page=query.page,
                page_size=query.page_size,
            )

        items = [
            AuditLogItemDto(
                id=record.id,
                actor_user_id=record.actor_user_id,
                actor_scope=AuditActorScope(record.actor_scope),
                actor_name_snapshot=record.actor_name_snapshot,
                event_type=AuditEventType(record.event_type),
                target_type=record.target_type,
                target_id=record.target_id,
                before_data=record.before_data,
                after_data=record.after_data,
                metadata=record.metadata_json,
                trace_id=record.trace_id,
                created_at=record.created_at,
            )
            for record in records
        ]
        return AuditLogListResponseDto(
            items=items,
            total=total,
            page=query.page,
            page_size=query.page_size,
        )
