from fastapi import Request
from redis.asyncio import Redis

from app.auth.errors import RateLimitError
from app.auth.tokens import hash_token
from app.redis_client import redis_client

GOOGLE_REQUESTS_PER_WINDOW = 10
EMAIL_LINKS_PER_IP_PER_WINDOW = 10
EMAIL_LINKS_PER_EMAIL_PER_WINDOW = 3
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


async def limit_email_link_requests(request: Request, email: str) -> None:
    """Counts requests for each client IP, then for each email address.

    Requests refused for their IP are not counted against the address."""
    ip_key = f"rate:email-link:ip:{client_ip_of(request)}"
    email_key = f"rate:email-link:email:{hash_token(email)}"
    if await count_request(redis_client, ip_key) > EMAIL_LINKS_PER_IP_PER_WINDOW:
        raise RateLimitError
    if await count_request(redis_client, email_key) > EMAIL_LINKS_PER_EMAIL_PER_WINDOW:
        raise RateLimitError
