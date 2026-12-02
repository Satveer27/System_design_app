from datetime import UTC, datetime, timedelta

import pytest
from app.fpl.errors import FplRateLimitError
from app.models import FplRequestPause
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from tasks import fpl_pause
from tasks.fpl_pause import FplPausedError, call_fpl, call_fpl_ignoring_pause

NOW = datetime(2026, 12, 2, 12, 0, tzinfo=UTC)


class Fetch:
    """Stands in for an FPL request and counts the calls."""

    def __init__(self, error: Exception | None = None) -> None:
        self.error = error
        self.calls: list[int] = []

    def __call__(self, number: int) -> bytes:
        self.calls.append(number)
        if self.error:
            raise self.error
        return b"body"


@pytest.fixture(autouse=True)
def now(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(fpl_pause, "utc_now", lambda: NOW)


async def paused_until(session: AsyncSession) -> list[datetime]:
    return list(await session.scalars(select(FplRequestPause.paused_until)))


async def test_a_request_is_sent_and_its_body_returned_when_not_paused(
    db_session: AsyncSession,
) -> None:
    fetch = Fetch()

    assert await call_fpl(db_session, fetch, 7) == b"body"

    assert fetch.calls == [7]
    assert await paused_until(db_session) == []


async def test_a_429_starts_a_pause_for_the_retry_after_time_and_is_raised(
    db_session: AsyncSession,
) -> None:
    fetch = Fetch(FplRateLimitError("429", timedelta(minutes=10)))

    with pytest.raises(FplRateLimitError):
        await call_fpl(db_session, fetch, 1)

    assert await paused_until(db_session) == [NOW + timedelta(minutes=10)]


async def test_no_request_is_sent_while_paused(db_session: AsyncSession) -> None:
    db_session.add(FplRequestPause(id=1, paused_until=NOW + timedelta(minutes=1)))
    fetch = Fetch()

    with pytest.raises(FplPausedError):
        await call_fpl(db_session, fetch, 1)

    assert fetch.calls == []


async def test_requests_resume_once_the_pause_has_passed(
    db_session: AsyncSession,
) -> None:
    db_session.add(FplRequestPause(id=1, paused_until=NOW - timedelta(seconds=1)))
    fetch = Fetch()

    assert await call_fpl(db_session, fetch, 1) == b"body"


async def test_a_request_can_be_sent_during_a_pause(db_session: AsyncSession) -> None:
    db_session.add(FplRequestPause(id=1, paused_until=NOW + timedelta(hours=1)))
    fetch = Fetch()

    assert await call_fpl_ignoring_pause(db_session, fetch, 3) == b"body"

    assert fetch.calls == [3]


async def test_a_second_429_replaces_the_pause_in_the_one_row(
    db_session: AsyncSession,
) -> None:
    await fpl_pause.pause_until(db_session, NOW + timedelta(minutes=5))
    fetch = Fetch(FplRateLimitError("429", timedelta(minutes=30)))

    with pytest.raises(FplRateLimitError):
        await call_fpl_ignoring_pause(db_session, fetch, 1)

    assert await paused_until(db_session) == [NOW + timedelta(minutes=30)]
