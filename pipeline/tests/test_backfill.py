from app.models import Fixture
from botocore.client import BaseClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from test_post_gameweek import (
    Fpl,
    keys,
    row_count,
    stop_after_gameweek_1,
    stored_fixtures,
)
from test_post_gameweek import fpl as fpl
from test_post_gameweek import players_loaded as players_loaded

from tasks.backfill import run_backfill
from tasks.raw_store import RawStore


async def test_loads_every_finished_gameweek_not_yet_stored(
    db_session: AsyncSession, store: RawStore, fpl: Fpl
) -> None:
    stop_after_gameweek_1(fpl)
    fpl.fixtures[-1]["started"] = True

    await run_backfill(db_session, store)

    assert fpl.live_requests == [1]
    assert await row_count(db_session) > 0
    stored = await stored_fixtures(db_session)
    finished = [f for f in stored.values() if f.finished]
    assert finished and all(f.stats_complete for f in finished)
    assert not any(f.stats_complete for f in stored.values() if not f.finished)


async def test_saves_each_gameweek_raw_response(
    db_session: AsyncSession, store: RawStore, s3: BaseClient, fpl: Fpl
) -> None:
    stop_after_gameweek_1(fpl)

    await run_backfill(db_session, store)

    assert any("live" in key for key in keys(s3, ""))


async def test_a_second_run_loads_nothing_new(
    db_session: AsyncSession, store: RawStore, fpl: Fpl
) -> None:
    stop_after_gameweek_1(fpl)
    await run_backfill(db_session, store)
    count = await row_count(db_session)

    await run_backfill(db_session, store)

    assert fpl.live_requests == [1]
    assert await row_count(db_session) == count
    assert await db_session.scalar(select(Fixture.id).limit(1)) is not None
