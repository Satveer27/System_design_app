import asyncio
import json
from collections.abc import Iterator
from datetime import datetime
from typing import Any

import pytest
from app.config import Settings
from app.fpl.errors import FplShapeError
from app.models import Club, Fixture, Gameweek, Player
from saved_player_list import FETCHED_AT, FIXTURE, LATER
from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, create_async_engine
from sqlalchemy.pool import NullPool

from tasks import daily_sync, raw_store
from tasks.load_clubs_gameweeks import load_clubs_gameweeks
from tasks.load_fixtures import load_fixtures, save_fixtures
from tasks.load_players import load_players
from tasks.raw_store import RawStore

FIXTURES = FIXTURE.with_name("fixtures.json")
MODELS = (Club, Gameweek, Player, Fixture)


def fpl_responses(
    monkeypatch: pytest.MonkeyPatch,
    player_list: bytes = FIXTURE.read_bytes(),
    fixtures: bytes = FIXTURES.read_bytes(),
) -> None:
    monkeypatch.setattr(daily_sync, "fetch_bootstrap", lambda: player_list)
    monkeypatch.setattr("tasks.load_fixtures.fetch_fixtures", lambda: fixtures)


def at(monkeypatch: pytest.MonkeyPatch, moment: datetime) -> None:
    monkeypatch.setattr(raw_store, "utc_now", lambda: moment)


async def run_job(session: AsyncSession, store: RawStore) -> None:
    daily_sync.save_player_list(store)
    save_fixtures(store)
    await daily_sync.check_stored_players(session, store)
    await load_clubs_gameweeks(session, store)
    await load_players(session, store)
    await load_fixtures(session, store)


async def stored(session: AsyncSession) -> dict[str, list[dict[str, Any]]]:
    """Every row of every loaded table without `fetched_at`."""
    tables = {}
    for model in MODELS:
        columns = [c for c in model.__table__.columns if c.name != "fetched_at"]
        result = await session.execute(select(*columns).order_by(model.id))
        tables[model.__tablename__] = [dict(row) for row in result.mappings()]
    return tables


async def row_count(session: AsyncSession) -> int:
    total = 0
    for model in MODELS:
        total += await session.scalar(select(func.count()).select_from(model)) or 0
    return total


async def test_job_loads_every_table(
    db_session: AsyncSession, store: RawStore, monkeypatch: pytest.MonkeyPatch
) -> None:
    fpl_responses(monkeypatch)
    at(monkeypatch, FETCHED_AT)

    await run_job(db_session, store)

    tables = await stored(db_session)
    assert len(tables["clubs"]) == 20
    assert tables["gameweeks"]
    assert tables["players"]
    assert len(tables["fixtures"]) == 380


async def test_running_the_job_twice_changes_nothing_but_fetched_at(
    db_session: AsyncSession, store: RawStore, monkeypatch: pytest.MonkeyPatch
) -> None:
    fpl_responses(monkeypatch)
    at(monkeypatch, FETCHED_AT)
    await run_job(db_session, store)
    first = await stored(db_session)

    at(monkeypatch, LATER)
    await run_job(db_session, store)

    assert await stored(db_session) == first


async def test_data_updated_at_is_the_latest_sync_time(
    db_session: AsyncSession, store: RawStore, monkeypatch: pytest.MonkeyPatch
) -> None:
    fpl_responses(monkeypatch)
    at(monkeypatch, FETCHED_AT)
    await run_job(db_session, store)
    at(monkeypatch, LATER)
    await run_job(db_session, store)

    for model in MODELS:
        assert await db_session.scalar(select(func.max(model.fetched_at))) == LATER


async def max_fetched_at(session: AsyncSession) -> list[datetime | None]:
    return [await session.scalar(select(func.max(m.fetched_at))) for m in MODELS]


def player_list_with(**changes: Any) -> bytes:
    return json.dumps(json.loads(FIXTURE.read_bytes()) | changes).encode()


def renamed_club_player_list(**changes: Any) -> bytes:
    teams = json.loads(FIXTURE.read_bytes())["teams"]
    teams[0]["name"] = "Renamed FC"
    return player_list_with(teams=teams, **changes)


@pytest.mark.parametrize(
    ("broken_player_list", "broken_fixtures"),
    [
        (player_list_with(teams=json.loads(FIXTURE.read_bytes())["teams"][:19]), None),
        (player_list_with(elements=[]), None),
        (
            renamed_club_player_list(
                elements=json.loads(FIXTURE.read_bytes())["elements"][:100]
            ),
            None,
        ),
        (None, json.dumps(json.loads(FIXTURES.read_bytes())[:379]).encode()),
    ],
    ids=["19 clubs", "no players", "under 85% of stored players", "379 fixtures"],
)
async def test_a_shape_error_stops_the_job_before_any_table_changes(
    db_session: AsyncSession,
    store: RawStore,
    monkeypatch: pytest.MonkeyPatch,
    broken_player_list: bytes | None,
    broken_fixtures: bytes | None,
) -> None:
    fpl_responses(monkeypatch)
    at(monkeypatch, FETCHED_AT)
    await run_job(db_session, store)
    before = await stored(db_session)

    at(monkeypatch, LATER)
    fpl_responses(
        monkeypatch,
        player_list=broken_player_list or FIXTURE.read_bytes(),
        fixtures=broken_fixtures or FIXTURES.read_bytes(),
    )
    with pytest.raises(FplShapeError):
        await run_job(db_session, store)

    assert await stored(db_session) == before
    assert await max_fetched_at(db_session) == [FETCHED_AT] * len(MODELS)


@pytest.fixture
def task_engine(monkeypatch: pytest.MonkeyPatch) -> Iterator[AsyncEngine]:
    """An engine without pooled connections, which the task functions use."""
    task_engine = create_async_engine(Settings().database_url, poolclass=NullPool)
    monkeypatch.setattr(daily_sync, "engine", task_engine)
    yield task_engine
    asyncio.run(delete_rows(task_engine))


async def count_rows(task_engine: AsyncEngine) -> list[int]:
    async with AsyncSession(task_engine) as session:
        return [len(rows) for rows in (await stored(session)).values()]


async def delete_rows(task_engine: AsyncEngine) -> None:
    async with AsyncSession(task_engine) as session:
        for model in MODELS[::-1]:
            await session.execute(delete(model))
        await session.commit()


def test_the_dag_task_functions_load_every_table_in_dag_order(
    store: RawStore, monkeypatch: pytest.MonkeyPatch, task_engine: AsyncEngine
) -> None:
    fpl_responses(monkeypatch)

    daily_sync.save_player_list_task()
    daily_sync.save_fixtures_task()
    daily_sync.check_stored_players_task()
    daily_sync.load_clubs_gameweeks_task()
    daily_sync.load_players_task()
    daily_sync.load_fixtures_task()

    player_count = len(json.loads(FIXTURE.read_bytes())["elements"])
    assert asyncio.run(count_rows(task_engine)) == [20, 38, player_count, 380]
