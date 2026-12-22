import asyncio
import sys

from sqlalchemy import text

from medhub_api.common.config import Settings, get_settings
from medhub_api.common.db.engine import create_db_engine
from medhub_api.common.redis.client import close_redis_client, create_redis_client
from medhub_api.common.utils.guardrails import ensure_non_production_env


async def reset_database_and_redis(settings: Settings | None = None) -> None:
    """清空 PostgreSQL public schema 與 Redis DB（嚴格阻擋 APP_ENV=production，對齊 D-16）。"""
    resolved_settings = settings or get_settings()
    ensure_non_production_env(resolved_settings.app_env, "reset_db 清空資料庫與 Redis")

    engine = create_db_engine(resolved_settings.database_url)
    redis_client = create_redis_client(resolved_settings.redis_url)
    try:
        async with engine.begin() as conn:
            await conn.execute(text("DROP SCHEMA IF EXISTS public CASCADE"))
            await conn.execute(text("CREATE SCHEMA public"))
        await redis_client.flushdb()  # pyright: ignore[reportUnknownMemberType]
    finally:
        await close_redis_client(redis_client)
        await engine.dispose()


def main() -> int:
    try:
        asyncio.run(reset_database_and_redis())
    except RuntimeError as exc:
        print(str(exc), file=sys.stderr)
        return 1
    print("已完成開發／提測環境資料庫與 Redis 清空重置。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
