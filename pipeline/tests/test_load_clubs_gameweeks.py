import json
from datetime import datetime
from typing import Any

import pytest
from app.fpl.errors import FplShapeError
from app.models import Club, Gameweek
from botocore.client import BaseClient
from conftest import BUCKET
from saved_player_list import (
    FETCHED_AT,
    FIXTURE,
    LATER,
    player_list,
    save_player_list,
)
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from tasks.load_clubs_gameweeks import load_clubs_gameweeks
from tasks.raw_store import RawStore, RawStoreError

Row = dict[str, Any]


async def stored_rows(session: AsyncSession, model: type[Club | Gameweek]) -> list[Row]:
    result = await session.execute(select(*model.__table__.columns).order_by(model.id))
    return [dict(row) for row in result.mappings()]


def expected_clubs(response: dict[str, Any], fetched_at: datetime) -> list[Row]:
    return [
        {
            "id": team["id"],
            "code": team["code"],
            "name": team["name"],
            "short_name": team["short_name"],
            "fetched_at": fetched_at,
        }
        for team in response["teams"]
    ]


def expected_gameweeks(response: dict[str, Any], fetched_at: datetime) -> list[Row]:
    return [
        {
            "id": event["id"],
            "deadline_time": datetime.fromisoformat(event["deadline_time"]),
            "is_current": event["is_current"],
            "is_next": event["is_next"],
            "finished": event["finished"],
            "data_checked": event["data_checked"],
            "fetched_at": fetched_at,
        }
        for event in response["events"]
    ]


async def assert_stored(
    session: AsyncSession, response: dict[str, Any], fetched_at: datetime
) -> None:
    assert await stored_rows(session, Club) == expected_clubs(response, fetched_at)
    assert await stored_rows(session, Gameweek) == expected_gameweeks(
        response, fetched_at
    )


async def test_clubs_and_gameweeks_are_loaded_from_the_saved_player_list(
    db_session: AsyncSession, store: RawStore, monkeypatch: pytest.MonkeyPatch
) -> None:
    save_player_list(store, monkeypatch, FIXTURE.read_bytes())

    await load_clubs_gameweeks(db_session, store)

    await assert_stored(db_session, player_list(), FETCHED_AT)
    assert len(await stored_rows(db_session, Club)) == 20
    assert len(await stored_rows(db_session, Gameweek)) == 38


async def test_loading_twice_gives_the_same_rows(
    db_session: AsyncSession, store: RawStore, monkeypatch: pytest.MonkeyPatch
) -> None:
    save_player_list(store, monkeypatch, FIXTURE.read_bytes())

    await load_clubs_gameweeks(db_session, store)
    await load_clubs_gameweeks(db_session, store)

    await assert_stored(db_session, player_list(), FETCHED_AT)


async def test_changed_deadlines_and_status_flags_are_updated(
    db_session: AsyncSession, store: RawStore, monkeypatch: pytest.MonkeyPatch
) -> None:
    save_player_list(store, monkeypatch, FIXTURE.read_bytes())
    await load_clubs_gameweeks(db_session, store)
    changed = player_list()
    gameweek = changed["events"][-1]
    gameweek["deadline_time"] = "2027-06-01T10:00:00Z"
    for flag in ("is_current", "is_next", "finished", "data_checked"):
        gameweek[flag] = not gameweek[flag]
    changed["teams"][0]["name"] = "Renamed"
    changed["teams"][0]["short_name"] = "REN"
    save_player_list(store, monkeypatch, json.dumps(changed).encode(), LATER)

    await load_clubs_gameweeks(db_session, store)

    await assert_stored(db_session, changed, LATER)


async def test_an_older_player_list_changes_nothing(
    db_session: AsyncSession,
    store: RawStore,
    s3: BaseClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    save_player_list(store, monkeypatch, FIXTURE.read_bytes(), LATER)
    await load_clubs_gameweeks(db_session, store)
    for item in s3.list_objects_v2(Bucket=BUCKET)["Contents"]:
        s3.delete_object(Bucket=BUCKET, Key=item["Key"])
    older = player_list()
    older["teams"][0]["name"] = "Old name"
    older["events"][0]["finished"] = not older["events"][0]["finished"]
    save_player_list(store, monkeypatch, json.dumps(older).encode(), FETCHED_AT)

    await load_clubs_gameweeks(db_session, store)

    await assert_stored(db_session, player_list(), LATER)


async def test_a_missing_player_list_is_an_error(
    db_session: AsyncSession, store: RawStore
) -> None:
    with pytest.raises(RawStoreError, match="No raw response"):
        await load_clubs_gameweeks(db_session, store)


@pytest.mark.parametrize("section", ["teams", "events"])
async def test_a_player_list_of_the_wrong_shape_saves_nothing(
    db_session: AsyncSession,
    store: RawStore,
    monkeypatch: pytest.MonkeyPatch,
    section: str,
) -> None:
    broken = player_list()
    del broken[section][-1]["id"]
    save_player_list(store, monkeypatch, json.dumps(broken).encode())

    with pytest.raises(FplShapeError):
        await load_clubs_gameweeks(db_session, store)

    assert await stored_rows(db_session, Club) == []
    assert await stored_rows(db_session, Gameweek) == []


@pytest.mark.parametrize("club_count", [0, 19, 21])
async def test_a_player_list_without_20_clubs_saves_nothing(
    db_session: AsyncSession,
    store: RawStore,
    monkeypatch: pytest.MonkeyPatch,
    club_count: int,
) -> None:
    response = player_list()
    teams = response["teams"]
    response["teams"] = [*teams, teams[0] | {"id": 21}][:club_count]
    save_player_list(store, monkeypatch, json.dumps(response).encode())

    with pytest.raises(FplShapeError, match=f"{club_count} clubs, expected 20"):
        await load_clubs_gameweeks(db_session, store)

    assert await stored_rows(db_session, Club) == []
    assert await stored_rows(db_session, Gameweek) == []


async def test_a_player_list_with_no_gameweeks_saves_nothing(
    db_session: AsyncSession, store: RawStore, monkeypatch: pytest.MonkeyPatch
) -> None:
    empty = player_list() | {"events": []}
    save_player_list(store, monkeypatch, json.dumps(empty).encode())

    with pytest.raises(FplShapeError, match="no gameweeks"):
        await load_clubs_gameweeks(db_session, store)

    assert await stored_rows(db_session, Club) == []
    assert await stored_rows(db_session, Gameweek) == []


@pytest.mark.parametrize("section", ["teams", "elements"])
@pytest.mark.parametrize("bad_code", ["abc", 1.5])
async def test_a_non_integer_code_saves_nothing(
    db_session: AsyncSession,
    store: RawStore,
    monkeypatch: pytest.MonkeyPatch,
    section: str,
    bad_code: object,
) -> None:
    broken = player_list()
    broken[section][-1]["code"] = bad_code
    save_player_list(store, monkeypatch, json.dumps(broken).encode())

    with pytest.raises(FplShapeError, match=f"{section}.code"):
        await load_clubs_gameweeks(db_session, store)

    assert await stored_rows(db_session, Club) == []


@pytest.mark.parametrize("missing", ["null", "deleted"])
async def test_a_club_without_a_code_is_stored_with_code_0(
    db_session: AsyncSession,
    store: RawStore,
    monkeypatch: pytest.MonkeyPatch,
    missing: str,
) -> None:
    changed = player_list()
    if missing == "null":
        changed["teams"][-1]["code"] = None
    else:
        del changed["teams"][-1]["code"]
    save_player_list(store, monkeypatch, json.dumps(changed).encode())

    await load_clubs_gameweeks(db_session, store)

    codes = [row["code"] for row in await stored_rows(db_session, Club)]
    assert codes == [team["code"] for team in changed["teams"][:-1]] + [0]
