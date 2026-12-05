from collections.abc import AsyncIterator
from contextlib import AbstractAsyncContextManager, asynccontextmanager

from fastapi import Request
from redis.asyncio import Redis

from app.auth.errors import InvalidCredentialsError, RateLimitError
from app.auth.tokens import hash_token
from app.redis_client import redis_client

WINDOW_SECONDS = 60
SIGN_UPS_PER_IP_PER_WINDOW = 5
SIGN_UP_WINDOW_SECONDS = 15 * 60
SIGN_INS_PER_IP_PER_WINDOW = 20
FAILED_SIGN_INS_PER_EMAIL = 10
FAILED_PASSWORD_CHANGES_PER_USER = 5
FAILURE_WINDOW_SECONDS = 15 * 60
EMAIL_LINK_COOLDOWN_SECONDS = 120


async def count_request(
    redis: Redis, key: str, window_seconds: int = WINDOW_SECONDS
) -> int:
    """Requests counted under `key` in the window that its first request opened."""
    async with redis.pipeline() as pipeline:
        pipeline.incr(key)
        pipeline.expire(key, window_seconds, nx=True)
        count, _ = await pipeline.execute()
    return int(count)


def client_ip_of(request: Request) -> str:
    return request.client.host if request.client else "unknown"


async def limit_sign_ups(request: Request) -> None:
    """Counts sign-up requests for each client IP."""
    key = f"rate:sign-up:ip:{client_ip_of(request)}"
    count = await count_request(redis_client, key, SIGN_UP_WINDOW_SECONDS)
    if count > SIGN_UPS_PER_IP_PER_WINDOW:
        raise RateLimitError


async def limit_sign_ins(request: Request) -> None:
    """Counts sign-in requests for each client IP."""
    key = f"rate:sign-in:ip:{client_ip_of(request)}"
    if await count_request(redis_client, key) > SIGN_INS_PER_IP_PER_WINDOW:
        raise RateLimitError


@asynccontextmanager
async def limit_failures(key: str, limit: int) -> AsyncIterator[None]:
    """Counts the attempt under `key` before it runs and refuses it over `limit`.
    The count is taken back unless the attempt raises InvalidCredentialsError."""
    if await count_request(redis_client, key, FAILURE_WINDOW_SECONDS) > limit:
        raise RateLimitError
    try:
        yield
    except InvalidCredentialsError:
        raise
    except Exception:
        await redis_client.decr(key)
        raise
    await redis_client.decr(key)


def limit_failed_sign_ins(email: str) -> AbstractAsyncContextManager[None]:
    key = f"rate:sign-in-failed:email:{hash_token(email)}"
    return limit_failures(key, FAILED_SIGN_INS_PER_EMAIL)


def limit_failed_password_changes(user_id: int) -> AbstractAsyncContextManager[None]:
    key = f"rate:password-change-failed:user:{user_id}"
    return limit_failures(key, FAILED_PASSWORD_CHANGES_PER_USER)


async def start_email_cooldown(email: str, action: str) -> None:
    """Starts the address's cooldown for this action."""
    key = f"rate:{action}:email:{hash_token(email)}"
    await redis_client.set(key, 1, ex=EMAIL_LINK_COOLDOWN_SECONDS)


async def require_no_email_cooldown(email: str, action: str) -> None:
    """Refuses the request while the address's cooldown for this action runs."""
    if await redis_client.exists(f"rate:{action}:email:{hash_token(email)}"):
        raise RateLimitError


async def limit_email_cooldown(email: str, action: str) -> None:
    """Allows one emailed link per address per cooldown, separately for each action."""
    email_key = f"rate:{action}:email:{hash_token(email)}"
    if not await redis_client.set(
        email_key, 1, ex=EMAIL_LINK_COOLDOWN_SECONDS, nx=True
    ):
        raise RateLimitError
