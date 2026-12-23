from datetime import datetime
from uuid import UUID

from sqlalchemy import ColumnElement, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from medhub_api.modules.audit.enums.audit_event_type import (
    OWNER_ONLY_AUDIT_EVENT_TYPES,
    AuditActorScope,
    AuditEventType,
)
from medhub_api.modules.audit.models.audit_log_model import AuditLogModel


class AuditRepository:
    """安全稽核純存取層：嚴禁提供 UPDATE 或 DELETE 方法，從資料層落實不可竄改（對齊 D-16）。"""

    async def insert(
        self,
        session: AsyncSession,
        *,
        clinic_id: UUID | None,
        actor_user_id: UUID | None,
        actor_scope: AuditActorScope,
        actor_name_snapshot: str | None,
        event_type: AuditEventType,
        target_type: str | None,
        target_id: UUID | None,
        target_is_clinic_owner: bool,
        before_data: dict[str, object] | None,
        after_data: dict[str, object] | None,
        metadata: dict[str, object],
        trace_id: str,
    ) -> AuditLogModel:
        record = AuditLogModel(
            clinic_id=clinic_id,
            actor_user_id=actor_user_id,
            actor_scope=actor_scope.value,
            actor_name_snapshot=actor_name_snapshot,
            event_type=event_type.value,
            target_type=target_type,
            target_id=target_id,
            target_is_clinic_owner=target_is_clinic_owner,
            before_data=before_data,
            after_data=after_data,
            metadata_json=metadata,
            trace_id=trace_id,
        )
        session.add(record)
        await session.flush()
        return record

    async def list_paginated(
        self,
        session: AsyncSession,
        *,
        clinic_id: UUID,
        include_platform_and_owner_events: bool,
        from_at: datetime | None = None,
        to_at: datetime | None = None,
        actor_user_id: UUID | None = None,
        event_type: AuditEventType | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> tuple[list[AuditLogModel], int]:
        """於 SQL WHERE 層強制套用診所隔離與角色分級過濾，並依 created_at DESC 分頁回傳（對齊 D-16、D-31）。"""
        conditions: list[ColumnElement[bool]] = [AuditLogModel.clinic_id == clinic_id]

        # 一般管理員（僅 AUDIT_READ_STAFF）於 SQL 層強制排除平台操作、政策異動及目標為負責人之紀錄
        if not include_platform_and_owner_events:
            conditions.append(AuditLogModel.actor_scope != AuditActorScope.PLATFORM.value)
            conditions.append(AuditLogModel.target_is_clinic_owner.is_(False))
            conditions.append(AuditLogModel.event_type.notin_(OWNER_ONLY_AUDIT_EVENT_TYPES))

        if from_at is not None:
            conditions.append(AuditLogModel.created_at >= from_at)
        if to_at is not None:
            conditions.append(AuditLogModel.created_at <= to_at)
        if actor_user_id is not None:
            conditions.append(AuditLogModel.actor_user_id == actor_user_id)
        if event_type is not None:
            conditions.append(AuditLogModel.event_type == event_type.value)

        count_stmt = select(func.count(AuditLogModel.id)).where(*conditions)
        total_result = await session.execute(count_stmt)
        total = int(total_result.scalar_one())

        offset = (page - 1) * page_size
        items_stmt = (
            select(AuditLogModel)
            .where(*conditions)
            .order_by(AuditLogModel.created_at.desc(), AuditLogModel.id.desc())
            .offset(offset)
            .limit(page_size)
        )
        items_result = await session.execute(items_stmt)
        return list(items_result.scalars().all()), total
