from medhub_api.common.dto.base_dto import BaseDto
from medhub_api.common.enums.app_env import AppEnv
from medhub_api.modules.health.enums.health_status import (
    DependencyHealthStatus,
    OverallHealthStatus,
)


class HealthServicesDto(BaseDto):
    """各相依服務健康明細。"""

    database: DependencyHealthStatus
    redis: DependencyHealthStatus


class HealthResponseDto(BaseDto):
    """GET /api/v1/health 回應契約（自動輸出 camelCase JSON，對齊 D-05、D-06）。"""

    status: OverallHealthStatus
    environment: AppEnv
    services: HealthServicesDto
    trace_id: str
