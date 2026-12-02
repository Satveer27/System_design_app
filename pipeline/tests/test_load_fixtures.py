import json
from datetime import datetime
from typing import Any

import pytest
from app.fpl.errors import FplRequestError, FplShapeError
from app.models import Fixture
from post_gameweek_helpers import BUCKET
from saved_player_list import FETCHED_AT, FIXTURE, LATER, save_player_list
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from tasks import load_fixtures as task
from tasks import raw_store
from tasks.load_clubs_gameweeks import load_clubs_gameweeks
from tasks.load_fixtures import load_fixtures, save_fixtures
from tasks.raw_store import RawStore, RawStoreError

SAVED_FIXTURES = FIXTURE.with_name("fixtures.json")

Row = dict[str, Any]


def fixture_list() -> list[Row]:
    fixtures: list[Row] = json.loads(SAVED_FIXTURES.read_bytes())
    return fixtures


def save_fixture_list(
    store: RawStore,
    monkeypatch: pytest.MonkeyPatch,
    fixtures: list[Row],
    fetched_at: datetime = FETCHED_AT,
) -> None:
    monkeypatch.setattr(raw_store, "utc_now", lambda: fetched_at)
    store.save("fixtures", json.dumps(fixtures).encode())


def expected_fixture(item: Row, fetched_at: datetime) -> Row:
    return {
        "id": item["id"],
        "gameweek_id": item["event"],
        "kickoff_time": datetime.fromisoformat(item["kickoff_time"])
        if item["kickoff_time"]
        else None,
        "home_club_id": item["team_h"],
        "away_club_id": item["team_a"],
        "home_score": item["team_h_score"],
        "away_score": item["team_a_score"],
        "started": item["started"],
        "finished": item["finished"],
        "home_difficulty": item["team_h_difficulty"],
        "away_difficulty": item["team_a_difficulty"],
        "fetched_at": fetched_at,
    }


async def stored_fixtures(session: AsyncSession) -> dict[int, Row]:
    columns = [c for c in Fixture.__table__.columns if c.name != "stats_complete"]
    result = await session.execute(select(*columns))
    return {row["id"]: dict(row) for row in result.mappings()}


@pytest.fixture(autouse=True)
async def clubs_loaded(
    db_session: AsyncSession, store: RawStore, monkeypatch: pytest.MonkeyPatch
) -> None:
    save_player_list(store, monkeypatch, FIXTURE.read_bytes())
    await load_clubs_gameweeks(db_session, store)


async def test_all_fixtures_are_loaded_from_the_saved_response(
    db_session: AsyncSession, store: RawStore, monkeypatch: pytest.MonkeyPatch
) -> None:
    save_fixture_list(store, monkeypatch, fixture_list())

    await load_fixtures(db_session, store)

    stored = await stored_fixtures(db_session)
    assert len(stored) == 380
    assert stored == {
        item["id"]: expected_fixture(item, FETCHED_AT) for item in fixture_list()
    }


async def test_a_fixture_without_a_gameweek_or_kickoff_time_is_loaded(
    db_session: AsyncSession, store: RawStore, monkeypatch: pytest.MonkeyPatch
) -> None:
    fixtures = fixture_list()
    fixtures[0] |= {"event": None, "kickoff_time": None}
    save_fixture_list(store, monkeypatch, fixtures)

    await load_fixtures(db_session, store)

    stored = (await stored_fixtures(db_session))[fixtures[0]["id"]]
    assert stored["gameweek_id"] is None
    assert stored["kickoff_time"] is None


@pytest.mark.parametrize("field", ["started", "finished"])
async def test_a_postponed_fixture_with_null_started_or_finished_is_stored_null(
    db_session: AsyncSession,
    store: RawStore,
    monkeypatch: pytest.MonkeyPatch,
    field: str,
) -> None:
    fixtures = fixture_list()
    fixtures[0][field] = None
    save_fixture_list(store, monkeypatch, fixtures)

    await load_fixtures(db_session, store)

    assert (await stored_fixtures(db_session))[fixtures[0]["id"]][field] is None


async def test_loading_twice_gives_the_same_rows(
    db_session: AsyncSession, store: RawStore, monkeypatch: pytest.MonkeyPatch
) -> None:
    save_fixture_list(store, monkeypatch, fixture_list())

    await load_fixtures(db_session, store)
    await load_fixtures(db_session, store)

    assert await stored_fixtures(db_session) == {
        item["id"]: expected_fixture(item, FETCHED_AT) for item in fixture_list()
    }


async def test_changed_kickoff_gameweek_and_score_are_updated(
    db_session: AsyncSession, store: RawStore, monkeypatch: pytest.MonkeyPatch
) -> None:
    save_fixture_list(store, monkeypatch, fixture_list())
    await load_fixtures(db_session, store)
    changed = fixture_list()
    changed[0] |= {
        "kickoff_time": "2026-09-05T11:30:00Z",
        "event": 3,
        "team_h_score": 4,
        "team_a_score": 2,
        "finished": True,
    }
    save_fixture_list(store, monkeypatch, changed, LATER)

    await load_fixtures(db_session, store)

    stored = await stored_fixtures(db_session)
    assert stored == {item["id"]: expected_fixture(item, LATER) for item in changed}


@pytest.mark.parametrize("field", ["id", "event", "kickoff_time", "team_h", "started"])
async def test_a_response_missing_a_field_is_rejected_and_nothing_is_stored(
    db_session: AsyncSession,
    store: RawStore,
    monkeypatch: pytest.MonkeyPatch,
    field: str,
) -> None:
    fixtures = fixture_list()
    del fixtures[5][field]
    save_fixture_list(store, monkeypatch, fixtures)

    with pytest.raises(FplShapeError, match="unexpected shape"):
        await load_fixtures(db_session, store)

    assert await stored_fixtures(db_session) == {}


async def test_a_response_with_too_few_fixtures_is_rejected(
    db_session: AsyncSession, store: RawStore, monkeypatch: pytest.MonkeyPatch
) -> None:
    save_fixture_list(store, monkeypatch, fixture_list()[:379])

    with pytest.raises(FplShapeError, match="379 fixtures, expected 380"):
        await load_fixtures(db_session, store)

    assert await stored_fixtures(db_session) == {}


async def test_loading_without_a_saved_response_fails(
    db_session: AsyncSession, store: RawStore
) -> None:
    with pytest.raises(RawStoreError):
        await load_fixtures(db_session, store)


def test_the_fetched_response_is_saved_unchanged(
    store: RawStore, s3: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    body = SAVED_FIXTURES.read_bytes()
    monkeypatch.setattr(task, "fetch_fixtures", lambda: body)

    save_fixtures(store)

    assert store.read_latest("fixtures").body == body
    assert s3.list_objects_v2(Bucket=BUCKET, Prefix="fixtures/")["KeyCount"] == 1


def test_a_response_with_the_wrong_shape_is_saved_then_rejected(
    store: RawStore, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(task, "fetch_fixtures", lambda: b'[{"id": 1}]')

    with pytest.raises(FplShapeError):
        save_fixtures(store)

    assert store.read_latest("fixtures").body == b'[{"id": 1}]'


def test_a_failed_fetch_saves_nothing(
    store: RawStore, monkeypatch: pytest.MonkeyPatch
) -> None:
    def fail() -> bytes:
        raise FplRequestError("down")

    monkeypatch.setattr(task, "fetch_fixtures", fail)

    with pytest.raises(FplRequestError):
        save_fixtures(store)

    with pytest.raises(RawStoreError):
        store.read_latest("fixtures")
