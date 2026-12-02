"""Pauses requests to FPL for a while after it answers 429. The pause is a row in
the database, so every task sees it."""

from collections.abc import Callable
from datetime import datetime

from app.fpl.errors import FplError, FplRateLimitError
from app.models import FplRequestPause
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from tasks.raw_store import utc_now

PAUSE_ID = 1


class FplPausedError(FplError):
    """FPL requests are paused after a 429."""


async def call_fpl[**P](
    session: AsyncSession,
    fetch: Callable[P, bytes],
    *args: P.args,
    **kwargs: P.kwargs,
) -> bytes:
    """Calls FPL unless requests are paused. A 429 starts a pause and is re-raised."""
    await raise_if_paused(session)
    return await call_fpl_ignoring_pause(session, fetch, *args, **kwargs)


async def call_fpl_ignoring_pause[**P](
    session: AsyncSession,
    fetch: Callable[P, bytes],
    *args: P.args,
    **kwargs: P.kwargs,
) -> bytes:
    """Calls FPL even during a pause. A 429 starts a pause and is re-raised."""
    try:
        return fetch(*args, **kwargs)
    except FplRateLimitError as error:
        await pause_until(session, utc_now() + error.retry_after)
        raise


async def raise_if_paused(session: AsyncSession) -> None:
    paused_until = await session.scalar(select(FplRequestPause.paused_until))
    if paused_until is not None and paused_until > utc_now():
        raise FplPausedError(f"FPL requests are paused until {paused_until}")


async def pause_until(session: AsyncSession, until: datetime) -> None:
    statement = insert(FplRequestPause).values(id=PAUSE_ID, paused_until=until)
    await session.execute(
        statement.on_conflict_do_update(
            index_elements=["id"],
            set_={"paused_until": statement.excluded.paused_until},
        )
    )
    await session.commit()
