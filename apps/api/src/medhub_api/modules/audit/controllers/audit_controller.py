from datetime import datetime
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query

from medhub_api.common.enums.account_scope import AccountScope
from medhub_api.common.security.auth_context import AuthContext
from medhub_api.common.security.permissions import Permission
from medhub_api.modules.audit.dependencies import get_list_audit_logs_query_use_case
from medhub_api.modules.audit.dto.audit_log_dto import AuditLogListResponseDto
from medhub_api.modules.audit.enums.audit_event_type import AuditEventType
from medhub_api.modules.audit.use_cases.queries.list_audit_logs_query_use_case import (
    ListAuditLogsQueryUseCase,
)
from medhub_api.modules.auth.guards import require_permissions

router = APIRouter(prefix="/audit-logs", tags=["audit"])


@router.get(
    "",
    response_model=AuditLogListResponseDto,
    summary="唯讀查詢安全稽核紀錄（依角色分級過濾）",
)
async def list_audit_logs(
    auth_context: Annotated[
        AuthContext,
        Depends(
            require_permissions(
                Permission.AUDIT_READ_ALL,
                Permission.AUDIT_READ_STAFF,
                expected_scope=AccountScope.CLINIC,
                require_all=False,
            )
        ),
    ],
    use_case: Annotated[ListAuditLogsQueryUseCase, Depends(get_list_audit_logs_query_use_case)],
    from_at: Annotated[datetime | None, Query(alias="from")] = None,
    to_at: Annotated[datetime | None, Query(alias="to")] = None,
    actor_user_id: Annotated[UUID | None, Query(alias="actorUserId")] = None,
    event_type: Annotated[AuditEventType | None, Query(alias="eventType")] = None,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(alias="pageSize", ge=1, le=100)] = 20,
) -> AuditLogListResponseDto:
    return await use_case.execute(
        auth_context=auth_context,
        from_at=from_at,
        to_at=to_at,
        actor_user_id=actor_user_id,
        event_type=event_type,
        page=page,
        page_size=page_size,
    )
