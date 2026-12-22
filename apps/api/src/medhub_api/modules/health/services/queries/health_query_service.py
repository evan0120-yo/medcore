from medhub_api.modules.health.dto.health_response_dto import HealthServicesDto
from medhub_api.modules.health.repositories.health_repository import HealthRepository


class HealthQueryService:
    """系統健康檢查查詢服務（協調 DB 與 Redis 相依探活並組裝結果）。"""

    def __init__(self, health_repository: HealthRepository) -> None:
        self._health_repository = health_repository

    async def probe_dependencies(self) -> HealthServicesDto:
        """依序探測 PostgreSQL 與 Redis 連線狀態。"""
        database_status = await self._health_repository.check_database()
        redis_status = await self._health_repository.check_redis()
        return HealthServicesDto(database=database_status, redis=redis_status)
