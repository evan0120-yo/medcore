from typing import Annotated, cast

from fastapi import Depends, Request
from redis.asyncio import Redis

from medhub_api.common.config import Settings
from medhub_api.common.db.unit_of_work import UnitOfWork
from medhub_api.modules.health.repositories.health_repository import HealthRepository
from medhub_api.modules.health.services.queries.health_query_service import HealthQueryService
from medhub_api.modules.health.use_cases.queries.get_health_query_use_case import (
    GetHealthQueryUseCase,
)


def get_app_settings(request: Request) -> Settings:
    """從 FastAPI app.state 取得目前應用程式環境設定。"""
    return cast(Settings, request.app.state.settings)


def get_uow(request: Request) -> UnitOfWork:
    """從 FastAPI app.state 取得共用的 UnitOfWork 實例。"""
    return cast(UnitOfWork, request.app.state.uow)


def get_redis_client(request: Request) -> Redis:
    """從 FastAPI app.state 取得由 lifespan 管理之 Async Redis Client。"""
    return cast(Redis, request.app.state.redis)


def get_health_repository(
    uow: Annotated[UnitOfWork, Depends(get_uow)],
    redis_client: Annotated[Redis, Depends(get_redis_client)],
) -> HealthRepository:
    """組裝 HealthRepository（Composition Root）。"""
    return HealthRepository(uow=uow, redis_client=redis_client)


def get_health_query_service(
    health_repository: Annotated[HealthRepository, Depends(get_health_repository)],
) -> HealthQueryService:
    """組裝 HealthQueryService。"""
    return HealthQueryService(health_repository=health_repository)


def get_health_query_use_case(
    settings: Annotated[Settings, Depends(get_app_settings)],
    health_query_service: Annotated[HealthQueryService, Depends(get_health_query_service)],
) -> GetHealthQueryUseCase:
    """組裝 GetHealthQueryUseCase 並注入至 Controller。"""
    return GetHealthQueryUseCase(
        settings=settings,
        health_query_service=health_query_service,
    )
