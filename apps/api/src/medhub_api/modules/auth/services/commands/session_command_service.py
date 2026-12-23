import secrets
from datetime import UTC, datetime
from uuid import UUID

from medhub_api.common.config import Settings
from medhub_api.common.enums.account_scope import AccountScope
from medhub_api.modules.auth.dto.auth_dto import SessionRecordDto
from medhub_api.modules.auth.enums.auth_method import AuthMethod
from medhub_api.modules.auth.repositories.redis_session_repository import RedisSessionRepository


class SessionCommandService:
    """工作階段建立、單裝置刪除與全裝置撤銷服務（對齊 D-03、D-13、D-23、D-24）。"""

    def __init__(
        self,
        settings: Settings,
        session_repository: RedisSessionRepository,
    ) -> None:
        self._settings = settings
        self._session_repository = session_repository

    async def create_session(
        self,
        *,
        user_id: UUID,
        account_scope: AccountScope,
        clinic_id: UUID | None,
        auth_method: AuthMethod,
        used_rescue_channel: bool = False,
    ) -> SessionRecordDto:
        # 256-bit 高熵隨機 Opaque Session Token（不承載業務資料、可 0 秒即時撤銷）
        session_id = secrets.token_urlsafe(32)
        record = SessionRecordDto(
            session_id=session_id,
            user_id=user_id,
            account_scope=account_scope,
            clinic_id=clinic_id,
            auth_method=auth_method,
            used_rescue_channel=used_rescue_channel,
            created_at=datetime.now(UTC),
        )
        await self._session_repository.save_session(
            record,
            ttl_seconds=self._settings.session_ttl_seconds,
        )
        return record

    async def delete_session(self, *, session_id: str, user_id: UUID | None = None) -> None:
        await self._session_repository.delete_session(session_id=session_id, user_id=user_id)

    async def revoke_all_user_sessions(self, user_id: UUID) -> int:
        return await self._session_repository.revoke_all_user_sessions(user_id)
