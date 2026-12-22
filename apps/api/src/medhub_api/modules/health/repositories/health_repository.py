import asyncio
import logging

from redis.asyncio import Redis
from sqlalchemy import text

from medhub_api.common.db.unit_of_work import UnitOfWork
from medhub_api.modules.health.enums.health_status import DependencyHealthStatus

logger = logging.getLogger(__name__)

DEFAULT_PROBE_TIMEOUT_SECONDS = 2.0


class HealthRepository:
    """系統相依探活存取層（僅負責實際探測 DB 與 Redis，不含業務彙總邏輯，對齊 D-04）。"""

    def __init__(
        self,
        uow: UnitOfWork,
        redis_client: Redis,
        *,
        timeout_seconds: float = DEFAULT_PROBE_TIMEOUT_SECONDS,
    ) -> None:
        self._uow = uow
        self._redis_client = redis_client
        self._timeout_seconds = timeout_seconds

    async def check_database(self) -> DependencyHealthStatus:
        """執行 PostgreSQL `SELECT 1`，逾時或連線異常時捕獲轉為 down。"""
        try:
            async with asyncio.timeout(self._timeout_seconds), self._uow.read_session() as session:
                await session.execute(text("SELECT 1"))
            return DependencyHealthStatus.UP
        except Exception as exc:
            logger.warning("PostgreSQL 健康檢查失敗: %s", exc)
            return DependencyHealthStatus.DOWN

    async def check_redis(self) -> DependencyHealthStatus:
        """執行 Redis `PING`，逾時或連線異常時捕獲轉為 down。"""
        try:
            async with asyncio.timeout(self._timeout_seconds):
                pong = await self._redis_client.ping()  # pyright: ignore[reportUnknownMemberType]
            return DependencyHealthStatus.UP if pong else DependencyHealthStatus.DOWN
        except Exception as exc:
            logger.warning("Redis 健康檢查失敗: %s", exc)
            return DependencyHealthStatus.DOWN
