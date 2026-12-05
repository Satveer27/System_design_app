import asyncio
import json
from collections.abc import Iterator
from datetime import datetime, timedelta
from decimal import Decimal
from typing import Any

import pytest
from app.config import Settings
from app.fpl.errors import FplShapeError
from app.models import Club, ExpectedPointsSnapshot, Fixture, Gameweek, Player
from botocore.client import BaseClient
from conftest import BUCKET
from saved_player_list import FETCHED_AT, FIXTURE, LATER
from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, create_async_engine
from sqlalchemy.pool import NullPool

from tasks import hourly_sync, pre_deadline, raw_store
from tasks.load_clubs_gameweeks import load_clubs_gameweeks
from tasks.load_fixtures import load_fixtures, save_fixtures
from tasks.load_players import load_players
from tasks.pre_deadline import run_pre_deadline
from tasks.raw_store import RawStore

FIXTURES = FIXTURE.with_name("fixtures.json")
MODELS = (Club, Gameweek, Player, Fixture)
ONE_HOUR = timedelta(hours=1)


def fpl_responses(
    monkeypatch: pytest.MonkeyPatch,
    player_list: bytes = FIXTURE.read_bytes(),
    fixtures: bytes = FIXTURES.read_bytes(),
) -> None:
    monkeypatch.setattr(hourly_sync, "fetch_bootstrap", lambda: player_list)
    monkeypatch.setattr("tasks.load_fixtures.fetch_fixtures", lambda: fixtures)


def at(monkeypatch: pytest.MonkeyPatch, moment: datetime) -> None:
    monkeypatch.setattr(raw_store, "utc_now", lambda: moment)
    monkeypatch.setattr(hourly_sync, "utc_now", lambda: moment)


async def run_job(session: AsyncSession, store: RawStore) -> None:
    """The steps in DAG order, with the fixtures branch last."""
    hourly_sync.save_player_list(store)
    await hourly_sync.check_stored_players(session, store)
    await load_clubs_gameweeks(session, store)
    await load_players(session, store)
    await run_pre_deadline(session, store, raw_store.utc_now())
    save_fixtures(store)
    await load_fixtures(session, store)


async def stored(session: AsyncSession) -> dict[str, list[dict[str, Any]]]:
    """Every row of every loaded table without `fetched_at`."""
    tables = {}
    for model in MODELS:
        columns = [c for c in model.__table__.columns if c.name != "fetched_at"]
        result = await session.execute(select(*columns).order_by(model.id))
        tables[model.__tablename__] = [dict(row) for row in result.mappings()]
    return tables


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
    "broken_player_list",
    [
        player_list_with(teams=json.loads(FIXTURE.read_bytes())["teams"][:19]),
        player_list_with(elements=[]),
        renamed_club_player_list(
            elements=json.loads(FIXTURE.read_bytes())["elements"][:100]
        ),
    ],
    ids=["19 clubs", "no players", "under 85% of stored players"],
)
async def test_a_broken_player_list_stops_the_job_before_any_table_changes(
    db_session: AsyncSession,
    store: RawStore,
    monkeypatch: pytest.MonkeyPatch,
    broken_player_list: bytes,
) -> None:
    fpl_responses(monkeypatch)
    at(monkeypatch, FETCHED_AT)
    await run_job(db_session, store)
    before = await stored(db_session)

    at(monkeypatch, LATER)
    fpl_responses(monkeypatch, player_list=broken_player_list)
    with pytest.raises(FplShapeError):
        await run_job(db_session, store)

    assert await stored(db_session) == before
    assert await max_fetched_at(db_session) == [FETCHED_AT] * len(MODELS)


async def test_broken_fixtures_change_no_fixture_and_still_load_the_player_list(
    db_session: AsyncSession, store: RawStore, monkeypatch: pytest.MonkeyPatch
) -> None:
    fpl_responses(monkeypatch)
    at(monkeypatch, FETCHED_AT)
    await run_job(db_session, store)
    before = await stored(db_session)

    at(monkeypatch, LATER)
    fpl_responses(
        monkeypatch,
        fixtures=json.dumps(json.loads(FIXTURES.read_bytes())[:379]).encode(),
    )
    with pytest.raises(FplShapeError):
        await run_job(db_session, store)

    assert await stored(db_session) == before
    assert await max_fetched_at(db_session) == [LATER, LATER, LATER, FETCHED_AT]


def player_list_changing_the_first_player(**changes: Any) -> bytes:
    elements = json.loads(FIXTURE.read_bytes())["elements"]
    elements[0] |= changes
    return player_list_with(elements=elements)


async def test_a_changed_price_is_stored_by_the_next_run(
    db_session: AsyncSession, store: RawStore, monkeypatch: pytest.MonkeyPatch
) -> None:
    fpl_responses(monkeypatch)
    at(monkeypatch, FETCHED_AT)
    await run_job(db_session, store)
    first = json.loads(FIXTURE.read_bytes())["elements"][0]

    at(monkeypatch, FETCHED_AT + ONE_HOUR)
    fpl_responses(
        monkeypatch,
        player_list=player_list_changing_the_first_player(
            now_cost=first["now_cost"] + 1
        ),
    )
    await run_job(db_session, store)

    player = await db_session.get(Player, first["id"], populate_existing=True)
    assert player is not None
    assert player.price == Decimal(first["now_cost"] + 1) / 10


async def next_deadline(session: AsyncSession) -> datetime:
    deadline = await session.scalar(
        select(Gameweek.deadline_time).where(Gameweek.is_next)
    )
    assert deadline is not None
    return deadline


async def snapshot_count(session: AsyncSession) -> int:
    count = await session.scalar(select(func.count(ExpectedPointsSnapshot.player_id)))
    return count or 0


async def test_the_run_in_the_last_hour_before_a_deadline_saves_the_snapshot_once(
    db_session: AsyncSession, store: RawStore, monkeypatch: pytest.MonkeyPatch
) -> None:
    fpl_responses(monkeypatch)
    at(monkeypatch, FETCHED_AT)
    await run_job(db_session, store)
    assert await snapshot_count(db_session) == 0
    deadline = await next_deadline(db_session)
    first = json.loads(FIXTURE.read_bytes())["elements"][0]

    at(monkeypatch, deadline - ONE_HOUR)
    await run_job(db_session, store)
    at(monkeypatch, deadline - timedelta(minutes=30))
    fpl_responses(
        monkeypatch, player_list=player_list_changing_the_first_player(ep_next="99.0")
    )
    await run_job(db_session, store)

    assert await snapshot_count(db_session) == len(
        json.loads(FIXTURE.read_bytes())["elements"]
    )
    row = await db_session.get(
        ExpectedPointsSnapshot, (await next_gameweek_id(db_session), first["id"])
    )
    assert row is not None
    assert row.saved_at == deadline - ONE_HOUR
    assert row.expected_points == Decimal(first["ep_next"])


async def next_gameweek_id(session: AsyncSession) -> int:
    gameweek_id = await session.scalar(select(Gameweek.id).where(Gameweek.is_next))
    assert gameweek_id is not None
    return gameweek_id


async def test_the_snapshot_includes_a_player_first_listed_in_that_run(
    db_session: AsyncSession, store: RawStore, monkeypatch: pytest.MonkeyPatch
) -> None:
    elements = json.loads(FIXTURE.read_bytes())["elements"]
    fpl_responses(monkeypatch, player_list=player_list_with(elements=elements[1:]))
    at(monkeypatch, FETCHED_AT)
    await run_job(db_session, store)
    deadline = await next_deadline(db_session)

    at(monkeypatch, deadline - ONE_HOUR)
    fpl_responses(monkeypatch)
    await run_job(db_session, store)

    gameweek_id = await next_gameweek_id(db_session)
    new_player = elements[0]["id"]
    assert await db_session.get(ExpectedPointsSnapshot, (gameweek_id, new_player))


async def test_a_deadline_moved_earlier_is_used_by_the_same_run(
    db_session: AsyncSession, store: RawStore, monkeypatch: pytest.MonkeyPatch
) -> None:
    fpl_responses(monkeypatch)
    at(monkeypatch, FETCHED_AT)
    await run_job(db_session, store)
    gameweek_id = await next_gameweek_id(db_session)
    now = FETCHED_AT + ONE_HOUR
    assert await next_deadline(db_session) - now > ONE_HOUR
    response = json.loads(FIXTURE.read_bytes())
    for event in response["events"]:
        if event["id"] == gameweek_id:
            event["deadline_time"] = (now + timedelta(minutes=30)).isoformat()

    at(monkeypatch, now)
    fpl_responses(monkeypatch, player_list=json.dumps(response).encode())
    await run_job(db_session, store)

    assert await snapshot_count(db_session) == len(response["elements"])


def raw_keys(s3: BaseClient, prefix: str) -> list[str]:
    listing = s3.list_objects_v2(Bucket=BUCKET, Prefix=prefix)
    return [item["Key"] for item in listing.get("Contents", [])]


async def test_every_run_saves_both_responses_unchanged(
    db_session: AsyncSession,
    store: RawStore,
    s3: BaseClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    fpl_responses(monkeypatch)
    at(monkeypatch, FETCHED_AT)
    await run_job(db_session, store)
    at(monkeypatch, LATER)
    await run_job(db_session, store)

    assert len(raw_keys(s3, "bootstrap-static/")) == 2
    assert len(raw_keys(s3, "fixtures/")) == 2
    assert store.read_latest("bootstrap-static").body == FIXTURE.read_bytes()
    assert store.read_latest("fixtures").body == FIXTURES.read_bytes()


@pytest.fixture
def task_engine(monkeypatch: pytest.MonkeyPatch) -> Iterator[AsyncEngine]:
    """An engine without pooled connections, which the task functions use."""
    task_engine = create_async_engine(Settings().database_url, poolclass=NullPool)
    monkeypatch.setattr(hourly_sync, "engine", task_engine)
    monkeypatch.setattr(pre_deadline, "send_alert", lambda message: None)
    yield task_engine
    asyncio.run(delete_rows(task_engine))


async def count_rows(task_engine: AsyncEngine) -> list[int]:
    async with AsyncSession(task_engine) as session:
        return [len(rows) for rows in (await stored(session)).values()]


async def delete_rows(task_engine: AsyncEngine) -> None:
    async with AsyncSession(task_engine) as session:
        for model in (ExpectedPointsSnapshot, *MODELS[::-1]):
            await session.execute(delete(model))
        await session.commit()


def test_the_dag_task_functions_load_every_table_in_dag_order(
    store: RawStore, monkeypatch: pytest.MonkeyPatch, task_engine: AsyncEngine
) -> None:
    fpl_responses(monkeypatch)
    at(monkeypatch, FETCHED_AT)

    hourly_sync.save_player_list_task()
    hourly_sync.check_stored_players_task()
    hourly_sync.load_clubs_gameweeks_task()
    hourly_sync.load_players_task()
    hourly_sync.save_expected_points_task()
    hourly_sync.save_fixtures_task()
    hourly_sync.load_fixtures_task()

    player_count = len(json.loads(FIXTURE.read_bytes())["elements"])
    assert asyncio.run(count_rows(task_engine)) == [20, 38, player_count, 380]
