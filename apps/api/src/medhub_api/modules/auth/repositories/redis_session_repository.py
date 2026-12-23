import json
from datetime import UTC, datetime
from typing import cast
from uuid import UUID

from redis.asyncio import Redis

from medhub_api.common.enums.account_scope import AccountScope
from medhub_api.modules.auth.dto.auth_dto import SessionRecordDto
from medhub_api.modules.auth.enums.auth_method import AuthMethod

_SESSION_KEY_PREFIX = "medhub:session:"
_USER_SESSIONS_KEY_PREFIX = "medhub:user_sessions:"


def _session_key(session_id: str) -> str:
    return f"{_SESSION_KEY_PREFIX}{session_id}"


def _user_sessions_key(user_id: UUID) -> str:
    return f"{_USER_SESSIONS_KEY_PREFIX}{user_id}"


class RedisSessionRepository:
    """Redis Opaque Session 純資料存取層（支援多裝置集合追蹤與 Pipeline 0 秒全撤銷，對齊 D-03、D-24）。"""

    def __init__(self, redis_client: Redis) -> None:
        self._redis = redis_client

    async def save_session(
        self,
        record: SessionRecordDto,
        *,
        ttl_seconds: int,
    ) -> None:
        payload = json.dumps(
            {
                "userId": str(record.user_id),
                "accountScope": record.account_scope.value,
                "clinicId": str(record.clinic_id) if record.clinic_id is not None else None,
                "authMethod": record.auth_method.value,
                "usedRescueChannel": record.used_rescue_channel,
                "createdAt": record.created_at.isoformat(),
            }
        )
        session_key = _session_key(record.session_id)
        user_set_key = _user_sessions_key(record.user_id)

        async with self._redis.pipeline(transaction=True) as pipe:
            pipe.set(session_key, payload, ex=ttl_seconds)
            pipe.sadd(user_set_key, record.session_id)
            pipe.expire(user_set_key, ttl_seconds)
            await pipe.execute()

    async def get_session(self, session_id: str) -> SessionRecordDto | None:
        raw_value = await self._redis.get(_session_key(session_id))
        if raw_value is None:
            return None

        raw_str = (
            raw_value.decode("utf-8")
            if isinstance(raw_value, (bytes, bytearray))
            else str(raw_value)
        )
        try:
            data = cast(dict[str, object], json.loads(raw_str))
            raw_clinic_id = data.get("clinicId")
            return SessionRecordDto(
                session_id=session_id,
                user_id=UUID(str(data["userId"])),
                account_scope=AccountScope(str(data["accountScope"])),
                clinic_id=UUID(str(raw_clinic_id)) if raw_clinic_id else None,
                auth_method=AuthMethod(str(data["authMethod"])),
                used_rescue_channel=bool(data.get("usedRescueChannel", False)),
                created_at=datetime.fromisoformat(str(data["createdAt"])).astimezone(UTC),
            )
        except Exception:
            return None

    async def delete_session(self, *, session_id: str, user_id: UUID | None = None) -> None:
        session_key = _session_key(session_id)
        if user_id is None:
            await self._redis.delete(session_key)
            return

        user_set_key = _user_sessions_key(user_id)
        async with self._redis.pipeline(transaction=True) as pipe:
            pipe.delete(session_key)
            pipe.srem(user_set_key, session_id)
            await pipe.execute()

    async def revoke_all_user_sessions(self, user_id: UUID) -> int:
        """透過 SMEMBERS ＋ Pipeline DEL 達成 0 秒全裝置撤銷（對齊 D-24）。"""
        user_set_key = _user_sessions_key(user_id)
        raw_members = await self._redis.smembers(user_set_key)  # pyright: ignore[reportGeneralTypeIssues]
        session_ids = [
            member.decode("utf-8") if isinstance(member, (bytes, bytearray)) else str(member)
            for member in raw_members
        ]
        if not session_ids:
            await self._redis.delete(user_set_key)
            return 0

        keys_to_delete = [_session_key(sid) for sid in session_ids]
        async with self._redis.pipeline(transaction=True) as pipe:
            pipe.delete(*keys_to_delete, user_set_key)
            await pipe.execute()

        return len(session_ids)
