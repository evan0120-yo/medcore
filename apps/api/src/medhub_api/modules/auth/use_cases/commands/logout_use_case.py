from medhub_api.common.enums.account_scope import AccountScope
from medhub_api.common.enums.clinic_role import ClinicRole
from medhub_api.common.security.auth_context import AuthContext
from medhub_api.modules.audit.dto.audit_log_dto import WriteAuditLogCommand
from medhub_api.modules.audit.enums.audit_event_type import AuditActorScope, AuditEventType
from medhub_api.modules.audit.use_cases.commands.write_audit_log_use_case import (
    WriteAuditLogUseCase,
)
from medhub_api.modules.auth.dto.auth_dto import MessageResponseDto
from medhub_api.modules.auth.services.commands.session_command_service import SessionCommandService


class LogoutUseCase:
    """單裝置精準登出流程（僅撤銷目前裝置，不影響其他已登入裝置，對齊 D-23）。"""

    def __init__(
        self,
        session_command_service: SessionCommandService,
        write_audit_log_use_case: WriteAuditLogUseCase,
    ) -> None:
        self._session_command_service = session_command_service
        self._write_audit_log_use_case = write_audit_log_use_case

    async def execute(self, auth_context: AuthContext) -> MessageResponseDto:
        # 1. 刪除目前裝置 Redis Session 並從 user_sessions 集合移除
        await self._session_command_service.delete_session(
            session_id=auth_context.session_id,
            user_id=auth_context.user_id,
        )

        # 2. 寫入 LOGOUT 安全稽核紀錄
        actor_scope = (
            AuditActorScope.PLATFORM
            if auth_context.account_scope == AccountScope.PLATFORM
            else AuditActorScope.CLINIC
        )
        await self._write_audit_log_use_case.execute(
            WriteAuditLogCommand(
                clinic_id=auth_context.clinic_id,
                actor_user_id=auth_context.user_id,
                actor_scope=actor_scope,
                actor_name_snapshot=auth_context.display_name,
                event_type=AuditEventType.LOGOUT,
                target_type="USER",
                target_id=auth_context.user_id,
                target_is_clinic_owner=ClinicRole.CLINIC_OWNER in auth_context.roles,
                metadata={"authMethod": auth_context.auth_method},
            )
        )

        # 3. 回傳成功確認供 Controller 清除 Cookie
        return MessageResponseDto(ok=True)
