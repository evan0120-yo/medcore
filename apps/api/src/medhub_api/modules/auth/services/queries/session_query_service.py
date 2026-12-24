from medhub_api.modules.auth.dto.auth_dto import SessionRecordDto
from medhub_api.modules.auth.repositories.redis_session_repository import RedisSessionRepository


class SessionQueryService:
    """工作階段唯讀查詢服務。"""

    def __init__(self, session_repository: RedisSessionRepository) -> None:
        self._session_repository = session_repository

    async def find_session(self, session_id: str) -> SessionRecordDto | None:
        return await self._session_repository.get_session(session_id)
