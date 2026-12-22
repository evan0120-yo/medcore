from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)


def create_db_engine(database_url: str) -> AsyncEngine:
    """建立使用 psycopg v3 之 SQLAlchemy 2.x AsyncEngine。"""
    return create_async_engine(
        database_url,
        pool_pre_ping=True,
        pool_recycle=300,
    )


def create_session_factory(engine: AsyncEngine) -> async_sessionmaker[AsyncSession]:
    """建立非同步 AsyncSession 工廠（關閉 expire_on_commit 避免離線屬性錯誤）。"""
    return async_sessionmaker(
        bind=engine,
        expire_on_commit=False,
        class_=AsyncSession,
    )
