import asyncio
from collections.abc import AsyncIterator
from uuid import uuid4

import pytest

from app.auth.errors import InvalidCredentialsError, RateLimitError
from app.auth.rate_limit import limit_failures
from app.redis_client import redis_client

LIMIT = 3


@pytest.fixture
async def key() -> AsyncIterator[str]:
    name = f"rate:test-failures:{uuid4().hex}"
    yield name
    await redis_client.delete(name)


async def attempt(key: str, succeeds: bool = False) -> int:
    """Status of one attempt that takes a moment and then fails or succeeds."""
    try:
        async with limit_failures(key, LIMIT):
            await asyncio.sleep(0.05)
            if not succeeds:
                raise InvalidCredentialsError
    except InvalidCredentialsError:
        return 401
    except RateLimitError:
        return 429
    return 200


async def test_concurrent_failures_get_no_more_attempts_than_the_limit(
    key: str,
) -> None:
    statuses = await asyncio.gather(*(attempt(key) for _ in range(8)))

    assert sorted(statuses) == [401] * LIMIT + [429] * 5


async def test_successes_do_not_use_up_the_limit(key: str) -> None:
    successes = [await attempt(key, succeeds=True) for _ in range(LIMIT + 1)]
    failures = [await attempt(key) for _ in range(LIMIT + 1)]

    assert successes == [200] * (LIMIT + 1)
    assert failures == [401] * LIMIT + [429]


async def test_an_attempt_that_raises_another_error_is_not_a_failure(
    key: str,
) -> None:
    for _ in range(LIMIT + 1):
        with pytest.raises(ValueError):
            async with limit_failures(key, LIMIT):
                raise ValueError

    assert await attempt(key) == 401
