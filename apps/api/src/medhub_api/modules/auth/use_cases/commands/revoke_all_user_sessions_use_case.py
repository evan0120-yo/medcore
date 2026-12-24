from uuid import UUID

from medhub_api.modules.auth.services.commands.session_command_service import SessionCommandService


class RevokeAllUserSessionsUseCase:
    """跨 Boundary 共用：0 秒撤銷指定帳號全部裝置之 Redis Session（對齊 01_02/D-24）。"""

    def __init__(self, session_command_service: SessionCommandService) -> None:
        self._session_command_service = session_command_service

    async def execute(self, user_id: UUID) -> int:
        # 1. 讀取該帳號 user_sessions 集合並以 Pipeline 批次刪除所有裝置 Session
        return await self._session_command_service.revoke_all_user_sessions(user_id)
