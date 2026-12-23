from medhub_api.common.enums.account_scope import AccountScope
from medhub_api.common.enums.clinic_role import ClinicRole
from medhub_api.common.security.auth_context import AuthContext
from medhub_api.modules.audit.dto.audit_log_dto import WriteAuditLogCommand
from medhub_api.modules.audit.enums.audit_event_type import AuditActorScope, AuditEventType
from medhub_api.modules.audit.use_cases.commands.write_audit_log_use_case import (
    WriteAuditLogUseCase,
)
from medhub_api.modules.auth.dto.auth_dto import LogoutAllResponseDto
from medhub_api.modules.auth.use_cases.commands.revoke_all_user_sessions_use_case import (
    RevokeAllUserSessionsUseCase,
)


class LogoutAllDevicesUseCase:
    """一鍵登出全部裝置流程（0 秒全裝置失效，對齊 D-24）。"""

    def __init__(
        self,
        revoke_all_user_sessions_use_case: RevokeAllUserSessionsUseCase,
        write_audit_log_use_case: WriteAuditLogUseCase,
    ) -> None:
        self._revoke_all_user_sessions_use_case = revoke_all_user_sessions_use_case
        self._write_audit_log_use_case = write_audit_log_use_case

    async def execute(self, auth_context: AuthContext) -> LogoutAllResponseDto:
        # 1. 呼叫跨 Boundary 共用撤銷 UseCase，0 秒清除該帳號所有裝置 Redis Session
        revoked_count = await self._revoke_all_user_sessions_use_case.execute(auth_context.user_id)

        # 2. 寫入 LOGOUT_ALL_DEVICES 安全稽核紀錄（附帶 revokedCount）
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
                event_type=AuditEventType.LOGOUT_ALL_DEVICES,
                target_type="USER",
                target_id=auth_context.user_id,
                target_is_clinic_owner=ClinicRole.CLINIC_OWNER in auth_context.roles,
                metadata={"revokedCount": revoked_count},
            )
        )

        # 3. 回傳撤銷筆數供 Controller 清除本機 Cookie
        return LogoutAllResponseDto(ok=True, revoked_count=revoked_count)
