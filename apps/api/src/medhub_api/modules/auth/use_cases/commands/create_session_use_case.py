from medhub_api.modules.auth.dto.auth_dto import CreateSessionCommand, SessionRecordDto
from medhub_api.modules.auth.services.commands.session_command_service import SessionCommandService


class CreateSessionUseCase:
    """建立新 Redis Opaque Session 並註冊裝置集合（供 platform 等跨 Boundary 呼叫）。"""

    def __init__(self, session_command_service: SessionCommandService) -> None:
        self._session_command_service = session_command_service

    async def execute(self, command: CreateSessionCommand) -> SessionRecordDto:
        # 1. 產生高熵 Opaque Session ID 並寫入 Redis 與 user_sessions 集合
        return await self._session_command_service.create_session(
            user_id=command.user_id,
            account_scope=command.account_scope,
            clinic_id=command.clinic_id,
            auth_method=command.auth_method,
            used_rescue_channel=command.used_rescue_channel,
        )
