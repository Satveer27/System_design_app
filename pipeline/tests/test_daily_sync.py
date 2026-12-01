import json
from datetime import datetime
from typing import Any

import pytest
from app.fpl.errors import FplShapeError
from app.models import Club, Fixture, Gameweek, Player
from saved_player_list import FETCHED_AT, FIXTURE, LATER
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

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


async def test_a_player_list_shape_error_stops_the_job_before_any_change(
    db_session: AsyncSession, store: RawStore, monkeypatch: pytest.MonkeyPatch
) -> None:
    broken = json.loads(FIXTURE.read_bytes())
    broken["teams"] = broken["teams"][:19]
    fpl_responses(monkeypatch, player_list=json.dumps(broken).encode())

    with pytest.raises(FplShapeError):
        await run_job(db_session, store)

    assert await row_count(db_session) == 0


async def test_a_fixtures_shape_error_stops_the_job_before_any_change(
    db_session: AsyncSession, store: RawStore, monkeypatch: pytest.MonkeyPatch
) -> None:
    fixtures = json.loads(FIXTURES.read_bytes())[:379]
    fpl_responses(monkeypatch, fixtures=json.dumps(fixtures).encode())

    with pytest.raises(FplShapeError):
        await run_job(db_session, store)

    assert await row_count(db_session) == 0
