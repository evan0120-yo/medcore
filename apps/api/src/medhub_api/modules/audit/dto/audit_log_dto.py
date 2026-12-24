from dataclasses import dataclass, field
from datetime import datetime
from uuid import UUID

from medhub_api.common.dto.base_dto import BaseDto
from medhub_api.modules.audit.enums.audit_event_type import AuditActorScope, AuditEventType


def _empty_metadata() -> dict[str, object]:
    return {}


@dataclass(frozen=True, slots=True)
class WriteAuditLogCommand:
    """寫入安全稽核命令（跨 Boundary 寫入用，metadata 嚴禁放明文密碼或原始卡號）。"""

    clinic_id: UUID | None
    actor_user_id: UUID | None
    actor_scope: AuditActorScope
    actor_name_snapshot: str | None
    event_type: AuditEventType
    target_type: str | None = None
    target_id: UUID | None = None
    target_is_clinic_owner: bool = False
    before_data: dict[str, object] | None = None
    after_data: dict[str, object] | None = None
    metadata: dict[str, object] = field(default_factory=_empty_metadata)
    trace_id: str | None = None


@dataclass(frozen=True, slots=True)
class ListAuditLogsQuery:
    """分頁查詢安全稽核條件。"""

    clinic_id: UUID
    include_platform_and_owner_events: bool
    from_at: datetime | None = None
    to_at: datetime | None = None
    actor_user_id: UUID | None = None
    event_type: AuditEventType | None = None
    page: int = 1
    page_size: int = 20


class AuditLogItemDto(BaseDto):
    """單筆安全稽核紀錄回應 DTO（camelCase）。"""

    id: UUID
    actor_user_id: UUID | None
    actor_scope: AuditActorScope
    actor_name_snapshot: str | None
    event_type: AuditEventType
    target_type: str | None
    target_id: UUID | None
    before_data: dict[str, object] | None
    after_data: dict[str, object] | None
    metadata: dict[str, object]
    trace_id: str
    created_at: datetime


class AuditLogListResponseDto(BaseDto):
    """安全稽核分頁查詢回應 DTO。"""

    items: list[AuditLogItemDto]
    total: int
    page: int
    page_size: int
