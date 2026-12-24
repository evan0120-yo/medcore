from datetime import datetime
from uuid import UUID

from medhub_api.common.enums.account_scope import AccountScope
from medhub_api.common.enums.error_code import ErrorCode
from medhub_api.common.exceptions.business_exception import BusinessException
from medhub_api.common.security.auth_context import AuthContext
from medhub_api.common.security.permissions import Permission
from medhub_api.modules.audit.dto.audit_log_dto import (
    AuditLogListResponseDto,
    ListAuditLogsQuery,
)
from medhub_api.modules.audit.enums.audit_event_type import AuditEventType
from medhub_api.modules.audit.services.queries.audit_query_service import AuditQueryService


class ListAuditLogsQueryUseCase:
    """安全稽核分級查詢流程（1:1 對齊 01_02 開發文件流程 7）。"""

    def __init__(self, audit_query_service: AuditQueryService) -> None:
        self._audit_query_service = audit_query_service

    async def execute(
        self,
        *,
        auth_context: AuthContext,
        from_at: datetime | None = None,
        to_at: datetime | None = None,
        actor_user_id: UUID | None = None,
        event_type: AuditEventType | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> AuditLogListResponseDto:
        # 1. 檢驗呼叫者為 CLINIC Scope 且具 AUDIT_READ_ALL 或 AUDIT_READ_STAFF（否則 403 FORBIDDEN）
        has_all = Permission.AUDIT_READ_ALL in auth_context.permissions
        has_staff = Permission.AUDIT_READ_STAFF in auth_context.permissions
        if (
            auth_context.account_scope != AccountScope.CLINIC
            or auth_context.clinic_id is None
            or not (has_all or has_staff)
        ):
            raise BusinessException(
                code=ErrorCode.FORBIDDEN,
                message_key="errors.auth.forbidden",
                status_code=403,
            )

        # 2. 決定查詢範圍旗標（具 AUDIT_READ_ALL 看全院含平台紀錄；僅 AUDIT_READ_STAFF 強制排除平台／政策／負責人紀錄）
        include_platform_and_owner_events = has_all

        # 3. 帶入 clinic_id、時間區間、actorUserId、eventType 與分頁參數查詢總筆數與清單
        query = ListAuditLogsQuery(
            clinic_id=auth_context.clinic_id,
            include_platform_and_owner_events=include_platform_and_owner_events,
            from_at=from_at,
            to_at=to_at,
            actor_user_id=actor_user_id,
            event_type=event_type,
            page=page,
            page_size=page_size,
        )

        # 4. 轉換為 AuditLogListResponseDto 回傳
        return await self._audit_query_service.list_audit_logs(query)
