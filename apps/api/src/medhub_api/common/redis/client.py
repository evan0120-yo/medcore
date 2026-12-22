from redis.asyncio import Redis


def create_redis_client(redis_url: str) -> Redis:
    """建立 Async Redis Client（解碼為 str，交由 FastAPI lifespan 統一管理生命週期，對齊 D-14）。"""
    return Redis.from_url(redis_url, decode_responses=True)  # pyright: ignore[reportUnknownMemberType]


async def close_redis_client(client: Redis) -> None:
    """關閉 Redis 連線池以確保零連線洩漏。"""
    await client.aclose()
