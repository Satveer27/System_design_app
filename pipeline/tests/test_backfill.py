import pytest
from botocore.client import BaseClient
from post_gameweek_helpers import (
    Fpl,
    keys,
    row_count,
    stats_of,
    stored_fixtures,
)
from sqlalchemy.ext.asyncio import AsyncSession

from tasks.backfill import run_backfill
from tasks.post_gameweek import LIVE_ENDPOINT
from tasks.raw_store import RawStore, key_prefix

pytestmark = pytest.mark.usefixtures("players_loaded")

FINISHED_GAMEWEEKS = [1, 2]
SAMPLE_PLAYER = 1


def finish_only_gameweeks_1_and_2(fpl: Fpl) -> None:
    """Gameweeks 1 and 2 are finished, one gameweek 3 fixture has started and the
    rest have not."""
    for item in fpl.fixtures:
        item["started"] = item["finished"] = item["event"] in FINISHED_GAMEWEEKS
    next(item for item in fpl.fixtures if item["event"] == 3)["started"] = True


async def test_loads_every_finished_gameweek_not_yet_stored(
    db_session: AsyncSession, store: RawStore, fpl: Fpl
) -> None:
    finish_only_gameweeks_1_and_2(fpl)

    await run_backfill(db_session, store)

    assert fpl.live_requests == FINISHED_GAMEWEEKS
    stored = (await stored_fixtures(db_session)).values()
    for fixture in stored:
        assert fixture.stats_complete == (fixture.gameweek_id in FINISHED_GAMEWEEKS)
    played = next(e for e in fpl.live["elements"] if e["id"] == SAMPLE_PLAYER)
    assert list(await stats_of(db_session, SAMPLE_PLAYER)) == [
        played["explain"][0]["fixture"]
    ]


async def test_saves_each_gameweek_raw_response(
    db_session: AsyncSession, store: RawStore, s3: BaseClient, fpl: Fpl
) -> None:
    finish_only_gameweeks_1_and_2(fpl)

    await run_backfill(db_session, store)

    for gameweek in FINISHED_GAMEWEEKS:
        assert len(keys(s3, key_prefix(LIVE_ENDPOINT, gameweek))) == 1


async def test_a_second_run_loads_nothing_new(
    db_session: AsyncSession, store: RawStore, fpl: Fpl
) -> None:
    finish_only_gameweeks_1_and_2(fpl)
    await run_backfill(db_session, store)
    count = await row_count(db_session)

    await run_backfill(db_session, store)

    assert fpl.live_requests == FINISHED_GAMEWEEKS
    assert await row_count(db_session) == count
