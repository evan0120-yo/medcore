from medhub_api.common.config import Settings
from medhub_api.common.middleware.trace_id import get_trace_id
from medhub_api.modules.health.dto.health_response_dto import HealthResponseDto
from medhub_api.modules.health.enums.health_status import (
    DependencyHealthStatus,
    OverallHealthStatus,
)
from medhub_api.modules.health.services.queries.health_query_service import HealthQueryService


class GetHealthQueryUseCase:
    """系統健康檢查查詢流程（1:1 對齊 01_01 開發文件.md §關鍵流程 #1）。"""

    def __init__(
        self,
        settings: Settings,
        health_query_service: HealthQueryService,
    ) -> None:
        self._settings = settings
        self._health_query_service = health_query_service

    async def execute(self) -> HealthResponseDto:
        # 1. 讀取目前系統執行環境設定與請求 trace_id
        environment = self._settings.app_env
        trace_id = get_trace_id()

        # 2. 透過 HealthQueryService 檢查 PostgreSQL 與 Redis 連線狀態
        services = await self._health_query_service.probe_dependencies()

        # 3. 彙總整體健康狀態（全 up → ok / 200；任一 down → degraded / 503）並回傳 DTO
        is_all_up = (
            services.database == DependencyHealthStatus.UP
            and services.redis == DependencyHealthStatus.UP
        )
        overall_status = OverallHealthStatus.OK if is_all_up else OverallHealthStatus.DEGRADED

        return HealthResponseDto(
            status=overall_status,
            environment=environment,
            services=services,
            trace_id=trace_id,
        )
