from fastapi import Request
from redis.asyncio import Redis

from app.auth.errors import RateLimitError
from app.redis_client import redis_client

GOOGLE_REQUESTS_PER_WINDOW = 10
WINDOW_SECONDS = 60


async def count_request(redis: Redis, key: str) -> int:
    """Requests counted under `key` in the window that its first request opened."""
    async with redis.pipeline() as pipeline:
        pipeline.incr(key)
        pipeline.expire(key, WINDOW_SECONDS, nx=True)
        count, _ = await pipeline.execute()
    return int(count)


async def limit_google_requests(request: Request) -> None:
    """Counts each client IP separately on each route."""
    client_ip = request.client.host if request.client else "unknown"
    key = f"rate:{request.url.path}:{client_ip}"
    if await count_request(redis_client, key) > GOOGLE_REQUESTS_PER_WINDOW:
        raise RateLimitError
