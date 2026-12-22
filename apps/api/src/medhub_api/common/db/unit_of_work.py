from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker


class UnitOfWork:
    """統一交易邊界控制器：將交易提交集中於 CommandUseCase，禁止 Repository 自行 commit（對齊 D-12）。"""

    def __init__(self, session_factory: async_sessionmaker[AsyncSession]) -> None:
        self._session_factory = session_factory

    @asynccontextmanager
    async def transaction(
        self,
        *,
        clinic_id: UUID | None = None,
        existing_session: AsyncSession | None = None,
    ) -> AsyncGenerator[AsyncSession, None]:
        """開啟單一交易；若傳入外部既有 session（跨 Boundary 串接）則改用 SAVEPOINT 不提前 commit。"""
        # 預留 Phase 2 多租戶 RLS 掛載點：未來啟用時於交易內執行 SET LOCAL app.current_clinic_id
        _ = clinic_id

        if existing_session is not None:
            async with existing_session.begin_nested():
                yield existing_session
            return

        async with self._session_factory() as session, session.begin():
            yield session

    @asynccontextmanager
    async def read_session(
        self,
        *,
        clinic_id: UUID | None = None,
    ) -> AsyncGenerator[AsyncSession, None]:
        """開啟唯讀查詢用 AsyncSession，供 QueryUseCase / QueryService 使用。"""
        # 預留 Phase 2 多租戶 RLS 掛載點
        _ = clinic_id

        async with self._session_factory() as session:
            yield session
