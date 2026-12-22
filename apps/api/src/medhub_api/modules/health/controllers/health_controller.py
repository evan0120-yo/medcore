from typing import Annotated

from fastapi import APIRouter, Depends, Response, status

from medhub_api.modules.health.dependencies import get_health_query_use_case
from medhub_api.modules.health.dto.health_response_dto import HealthResponseDto
from medhub_api.modules.health.enums.health_status import OverallHealthStatus
from medhub_api.modules.health.use_cases.queries.get_health_query_use_case import (
    GetHealthQueryUseCase,
)

router = APIRouter(prefix="/health", tags=["health"])


@router.get(
    "",
    operation_id="getHealthStatus",
    response_model=HealthResponseDto,
    responses={
        status.HTTP_503_SERVICE_UNAVAILABLE: {
            "model": HealthResponseDto,
            "description": "任一相依服務（PostgreSQL 或 Redis）異常降級",
        }
    },
)
async def get_health(
    response: Response,
    use_case: Annotated[GetHealthQueryUseCase, Depends(get_health_query_use_case)],
) -> HealthResponseDto:
    """公開系統健康檢查端點（零業務邏輯，純轉交 UseCase 並依結果設定 200 / 503，對齊 D-02、D-05）。"""
    result = await use_case.execute()
    response.status_code = (
        status.HTTP_200_OK
        if result.status == OverallHealthStatus.OK
        else status.HTTP_503_SERVICE_UNAVAILABLE
    )
    return result
