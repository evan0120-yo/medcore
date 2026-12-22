from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from typing import cast

from fastapi import FastAPI
from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncSession

from medhub_api.common.config import Settings
from medhub_api.common.db.unit_of_work import UnitOfWork
from medhub_api.common.enums.app_env import AppEnv
from medhub_api.main import create_app


class FakeAsyncSession:
    """僅供健康檢查整合測試模擬資料庫查詢行為之輕量替身。"""

    def __init__(self, *, should_fail: bool = False) -> None:
        self._should_fail = should_fail

    async def execute(self, _statement: object) -> None:
        if self._should_fail:
            raise ConnectionError("模擬 PostgreSQL 連線中斷")


class FakeUnitOfWork(UnitOfWork):
    """替換真實資料庫連線池的測試用 UnitOfWork，驗證完整四層流程不依賴外部 DB。"""

    def __init__(self, *, db_should_fail: bool = False) -> None:
        self._db_should_fail = db_should_fail

    @asynccontextmanager
    async def read_session(self, *, clinic_id: object = None) -> AsyncGenerator[AsyncSession, None]:
        _ = clinic_id
        yield cast(AsyncSession, FakeAsyncSession(should_fail=self._db_should_fail))


class FakeRedisClient:
    """模擬 Redis PING 成功或斷線異常之測試替身。"""

    def __init__(self, *, should_fail: bool = False) -> None:
        self._should_fail = should_fail

    async def ping(self) -> bool:
        if self._should_fail:
            raise ConnectionError("模擬 Redis 連線中斷")
        return True

    async def aclose(self) -> None:
        return None


def build_test_app(
    *,
    db_should_fail: bool = False,
    redis_should_fail: bool = False,
    app_env: AppEnv = AppEnv.TEST,
) -> FastAPI:
    """建立掛載模擬 DB/Redis 狀態之獨立 FastAPI 測試實例，不觸碰真實外部服務。"""
    settings = Settings(app_env=app_env)
    app = create_app(settings=settings)
    app.state.settings = settings
    app.state.uow = FakeUnitOfWork(db_should_fail=db_should_fail)
    app.state.redis = cast(Redis, FakeRedisClient(should_fail=redis_should_fail))
    return app
