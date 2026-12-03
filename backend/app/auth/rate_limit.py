from fastapi import Request
from redis.asyncio import Redis

from app.auth.errors import RateLimitError
from app.auth.tokens import hash_token
from app.redis_client import redis_client

GOOGLE_REQUESTS_PER_WINDOW = 10
SIGN_UPS_PER_IP_PER_WINDOW = 10
EMAIL_LINK_COOLDOWN_SECONDS = 120
WINDOW_SECONDS = 60


async def count_request(redis: Redis, key: str) -> int:
    """Requests counted under `key` in the window that its first request opened."""
    async with redis.pipeline() as pipeline:
        pipeline.incr(key)
        pipeline.expire(key, WINDOW_SECONDS, nx=True)
        count, _ = await pipeline.execute()
    return int(count)


def client_ip_of(request: Request) -> str:
    return request.client.host if request.client else "unknown"


async def limit_google_requests(request: Request) -> None:
    """Counts each client IP separately on each route."""
    client_ip = client_ip_of(request)
    key = f"rate:{request.url.path}:{client_ip}"
    if await count_request(redis_client, key) > GOOGLE_REQUESTS_PER_WINDOW:
        raise RateLimitError


async def limit_sign_ups(request: Request) -> None:
    """Counts sign-up requests for each client IP."""
    key = f"rate:sign-up:ip:{client_ip_of(request)}"
    if await count_request(redis_client, key) > SIGN_UPS_PER_IP_PER_WINDOW:
        raise RateLimitError


async def start_email_cooldown(email: str, action: str) -> None:
    """Starts the address's cooldown for this action."""
    key = f"rate:{action}:email:{hash_token(email)}"
    await redis_client.set(key, 1, ex=EMAIL_LINK_COOLDOWN_SECONDS)


async def limit_email_cooldown(email: str, action: str) -> None:
    """Allows one emailed link per address per cooldown, separately for each action."""
    email_key = f"rate:{action}:email:{hash_token(email)}"
    if not await redis_client.set(
        email_key, 1, ex=EMAIL_LINK_COOLDOWN_SECONDS, nx=True
    ):
        raise RateLimitError
