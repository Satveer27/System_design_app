import json
from datetime import datetime
from decimal import Decimal
from typing import Any
from unittest.mock import AsyncMock

import pytest
from app.fpl.bootstrap import Position
from app.fpl.errors import FplShapeError
from app.models import Club, Player
from botocore.client import BaseClient
from conftest import BUCKET
from saved_player_list import (
    FETCHED_AT,
    FIXTURE,
    LATER,
    player_list,
    save_player_list,
)
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from tasks import load_clubs_gameweeks as clubs_task
from tasks.load_clubs_gameweeks import load_clubs_gameweeks
from tasks.load_players import load_players
from tasks.raw_store import RawStore, RawStoreError

Row = dict[str, Any]


@pytest.fixture(autouse=True)
async def clubs_loaded(
    db_session: AsyncSession, store: RawStore, monkeypatch: pytest.MonkeyPatch
) -> None:
    save_player_list(store, monkeypatch, FIXTURE.read_bytes())
    await load_clubs_gameweeks(db_session, store)


async def stored_players(session: AsyncSession) -> dict[int, Row]:
    result = await session.execute(select(*Player.__table__.columns))
    return {row["id"]: dict(row) for row in result.mappings()}


def expected_player(element: dict[str, Any], fetched_at: datetime) -> Row:
    same_name = (
        "id",
        "code",
        "first_name",
        "second_name",
        "web_name",
        "status",
        "news",
        "chance_of_playing_next_round",
        "total_points",
        "minutes",
        "goals_scored",
        "assists",
        "clean_sheets",
        "goals_conceded",
        "saves",
        "bonus",
        "bps",
    )
    return {name: element[name] for name in same_name} | {
        "club_id": element["team"],
        "position": Position(element["element_type"]),
        "price": Decimal(element["now_cost"]) / 10,
        "start_price": Decimal(element["now_cost"] - element["cost_change_start"]) / 10,
        "ownership_pct": Decimal(element["selected_by_percent"]),
        "form": Decimal(element["form"]),
        "expected_goals": Decimal(element["expected_goals"]),
        "expected_assists": Decimal(element["expected_assists"]),
        "fpl_expected_points_next": Decimal(element["ep_next"]),
        "fetched_at": fetched_at,
    }


def expected_players(response: dict[str, Any], fetched_at: datetime) -> dict[int, Row]:
    return {
        element["id"]: expected_player(element, fetched_at)
        for element in response["elements"]
    }


def save_changed_player_list(
    store: RawStore,
    monkeypatch: pytest.MonkeyPatch,
    response: dict[str, Any],
    fetched_at: datetime = LATER,
) -> None:
    save_player_list(store, monkeypatch, json.dumps(response).encode(), fetched_at)


async def test_all_players_are_loaded_from_the_saved_player_list(
    db_session: AsyncSession, store: RawStore
) -> None:
    await load_players(db_session, store)

    stored = await stored_players(db_session)
    assert stored == expected_players(player_list(), FETCHED_AT)
    assert len(stored) == len(player_list()["elements"])


async def test_prices_are_stored_in_millions(
    db_session: AsyncSession, store: RawStore, monkeypatch: pytest.MonkeyPatch
) -> None:
    response = player_list()
    response["elements"][0]["now_cost"] = 145
    save_changed_player_list(store, monkeypatch, response)

    await load_players(db_session, store)

    stored = await stored_players(db_session)
    assert stored[response["elements"][0]["id"]]["price"] == Decimal("14.5")


async def test_the_start_price_is_the_price_less_the_change_since_the_start(
    db_session: AsyncSession, store: RawStore, monkeypatch: pytest.MonkeyPatch
) -> None:
    response = player_list()
    response["elements"][0]["now_cost"] = 145
    response["elements"][0]["cost_change_start"] = -5
    save_changed_player_list(store, monkeypatch, response)

    await load_players(db_session, store)

    stored = await stored_players(db_session)
    assert stored[response["elements"][0]["id"]]["start_price"] == Decimal("15.0")


async def test_a_player_without_expected_points_is_loaded(
    db_session: AsyncSession, store: RawStore, monkeypatch: pytest.MonkeyPatch
) -> None:
    response = player_list()
    response["elements"][0]["ep_next"] = None
    save_changed_player_list(store, monkeypatch, response)

    await load_players(db_session, store)

    stored = await stored_players(db_session)
    assert stored[response["elements"][0]["id"]]["fpl_expected_points_next"] is None


async def test_loading_twice_gives_the_same_rows(
    db_session: AsyncSession, store: RawStore
) -> None:
    await load_players(db_session, store)
    await load_players(db_session, store)

    assert await stored_players(db_session) == expected_players(
        player_list(), FETCHED_AT
    )


async def test_changed_prices_and_news_are_updated(
    db_session: AsyncSession, store: RawStore, monkeypatch: pytest.MonkeyPatch
) -> None:
    await load_players(db_session, store)
    changed = player_list()
    changed["elements"][0] |= {
        "now_cost": changed["elements"][0]["now_cost"] + 1,
        "news": "Knock - 75% chance of playing",
        "status": "d",
        "chance_of_playing_next_round": 75,
        "selected_by_percent": "12.3",
        "ep_next": "6.7",
    }
    save_changed_player_list(store, monkeypatch, changed)

    await load_players(db_session, store)

    assert await stored_players(db_session) == expected_players(changed, LATER)


async def test_a_player_who_left_the_game_is_kept_and_marked_unavailable(
    db_session: AsyncSession, store: RawStore, monkeypatch: pytest.MonkeyPatch
) -> None:
    await load_players(db_session, store)
    changed = player_list()
    departed = changed["elements"].pop(0)
    assert departed["status"] == "a"
    save_changed_player_list(store, monkeypatch, changed)

    await load_players(db_session, store)
    await load_players(db_session, store)

    assert await stored_players(db_session) == expected_players(changed, LATER) | {
        departed["id"]: expected_player(departed, LATER)
        | {
            "status": "u",
            "chance_of_playing_next_round": None,
            "fpl_expected_points_next": None,
        }
    }


async def reset_codes(session: AsyncSession) -> None:
    await session.execute(update(Club).values(code=0))
    await session.execute(update(Player).values(code=0))


async def test_stored_codes_of_0_are_overwritten_by_the_next_load(
    db_session: AsyncSession, store: RawStore, monkeypatch: pytest.MonkeyPatch
) -> None:
    await load_players(db_session, store)
    await reset_codes(db_session)
    save_changed_player_list(store, monkeypatch, player_list())

    await load_clubs_gameweeks(db_session, store)
    await load_players(db_session, store)

    assert await stored_players(db_session) == expected_players(player_list(), LATER)
    clubs = await db_session.scalars(select(Club.code).order_by(Club.id))
    assert list(clubs) == [team["code"] for team in player_list()["teams"]]


async def test_a_player_missing_from_the_list_keeps_a_stored_code_of_0(
    db_session: AsyncSession, store: RawStore, monkeypatch: pytest.MonkeyPatch
) -> None:
    await load_players(db_session, store)
    await reset_codes(db_session)
    changed = player_list()
    departed = changed["elements"].pop(0)
    save_changed_player_list(store, monkeypatch, changed)

    await load_players(db_session, store)

    stored = await stored_players(db_session)
    assert stored[departed["id"]]["code"] == 0
    assert (
        stored[changed["elements"][0]["id"]]["code"] == changed["elements"][0]["code"]
    )


@pytest.mark.parametrize("bad_code", ["abc", 1.5])
async def test_a_player_with_a_non_integer_code_changes_nothing(
    db_session: AsyncSession,
    store: RawStore,
    monkeypatch: pytest.MonkeyPatch,
    bad_code: object,
) -> None:
    await load_players(db_session, store)
    broken = player_list()
    broken["elements"][-1]["code"] = bad_code
    save_changed_player_list(store, monkeypatch, broken)

    with pytest.raises(FplShapeError, match="elements.code"):
        await load_players(db_session, store)

    assert await stored_players(db_session) == expected_players(
        player_list(), FETCHED_AT
    )


@pytest.mark.parametrize("missing", ["null", "deleted"])
async def test_a_player_without_a_code_is_stored_with_code_0(
    db_session: AsyncSession,
    store: RawStore,
    monkeypatch: pytest.MonkeyPatch,
    missing: str,
) -> None:
    changed = player_list()
    if missing == "null":
        changed["elements"][-1]["code"] = None
    else:
        del changed["elements"][-1]["code"]
    save_changed_player_list(store, monkeypatch, changed)

    await load_players(db_session, store)

    stored = await stored_players(db_session)
    assert stored[changed["elements"][-1]["id"]]["code"] == 0
    assert (
        stored[changed["elements"][0]["id"]]["code"] == changed["elements"][0]["code"]
    )


async def test_a_player_who_returns_is_updated_from_the_list(
    db_session: AsyncSession, store: RawStore, monkeypatch: pytest.MonkeyPatch
) -> None:
    without_first = player_list()
    del without_first["elements"][0]
    await load_players(db_session, store)
    save_changed_player_list(store, monkeypatch, without_first, LATER)
    await load_players(db_session, store)
    latest = LATER.replace(hour=13)
    save_changed_player_list(store, monkeypatch, player_list(), latest)

    await load_players(db_session, store)

    assert await stored_players(db_session) == expected_players(player_list(), latest)


async def test_an_older_player_list_changes_nothing(
    db_session: AsyncSession,
    store: RawStore,
    s3: BaseClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    save_changed_player_list(store, monkeypatch, player_list(), LATER)
    await load_players(db_session, store)
    for item in s3.list_objects_v2(Bucket=BUCKET)["Contents"]:
        s3.delete_object(Bucket=BUCKET, Key=item["Key"])
    older = player_list()
    del older["elements"][0]
    older["elements"][0]["news"] = "Old news"
    save_changed_player_list(store, monkeypatch, older, FETCHED_AT)

    await load_players(db_session, store)

    assert await stored_players(db_session) == expected_players(player_list(), LATER)


async def test_a_missing_player_list_is_an_error(
    db_session: AsyncSession, store: RawStore, s3: BaseClient
) -> None:
    for item in s3.list_objects_v2(Bucket=BUCKET)["Contents"]:
        s3.delete_object(Bucket=BUCKET, Key=item["Key"])

    with pytest.raises(RawStoreError, match="No raw response"):
        await load_players(db_session, store)


async def test_a_player_list_of_the_wrong_shape_changes_nothing(
    db_session: AsyncSession, store: RawStore, monkeypatch: pytest.MonkeyPatch
) -> None:
    await load_players(db_session, store)
    broken = player_list()
    del broken["elements"][-1]["now_cost"]
    save_changed_player_list(store, monkeypatch, broken)

    with pytest.raises(FplShapeError):
        await load_players(db_session, store)

    assert await stored_players(db_session) == expected_players(
        player_list(), FETCHED_AT
    )


async def test_a_player_list_with_an_unknown_status_changes_nothing(
    db_session: AsyncSession, store: RawStore, monkeypatch: pytest.MonkeyPatch
) -> None:
    await load_players(db_session, store)
    broken = player_list()
    broken["elements"][-1]["status"] = "x"
    save_changed_player_list(store, monkeypatch, broken)

    with pytest.raises(FplShapeError, match="elements.status"):
        await load_players(db_session, store)

    assert await stored_players(db_session) == expected_players(
        player_list(), FETCHED_AT
    )


async def test_a_player_list_with_no_players_changes_nothing(
    db_session: AsyncSession, store: RawStore, monkeypatch: pytest.MonkeyPatch
) -> None:
    await load_players(db_session, store)
    save_changed_player_list(store, monkeypatch, player_list() | {"elements": []})

    with pytest.raises(FplShapeError, match="0 of 569"):
        await load_players(db_session, store)

    assert await stored_players(db_session) == expected_players(
        player_list(), FETCHED_AT
    )


def listed_ids_at_share(kept_available: int) -> dict[str, Any]:
    """The player list cut to this many of the players not marked unavailable."""
    response = player_list()
    available = [item for item in response["elements"] if item["status"] != "u"]
    assert len(available) == 569
    response["elements"] = available[:kept_available]
    return response


async def test_a_list_with_85_percent_of_available_players_is_loaded(
    db_session: AsyncSession, store: RawStore, monkeypatch: pytest.MonkeyPatch
) -> None:
    await load_players(db_session, store)
    save_changed_player_list(store, monkeypatch, listed_ids_at_share(484))

    await load_players(db_session, store)

    stored = await stored_players(db_session)
    assert sum(row["status"] != "u" for row in stored.values()) == 484


async def test_a_list_under_85_percent_of_available_players_changes_nothing(
    db_session: AsyncSession, store: RawStore, monkeypatch: pytest.MonkeyPatch
) -> None:
    await load_players(db_session, store)
    save_changed_player_list(store, monkeypatch, listed_ids_at_share(483))

    with pytest.raises(FplShapeError, match="483 of 569"):
        await load_players(db_session, store)

    assert await stored_players(db_session) == expected_players(
        player_list(), FETCHED_AT
    )


async def test_players_are_upserted_in_batches(
    db_session: AsyncSession, store: RawStore, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(clubs_task, "UPSERT_BATCH_SIZE", 100)
    execute = AsyncMock(wraps=db_session.execute)
    monkeypatch.setattr(db_session, "execute", execute)

    await load_players(db_session, store)

    inserts = [call for call in execute.await_args_list if call.args[0].is_insert]
    assert len(inserts) == 7
    assert await stored_players(db_session) == expected_players(
        player_list(), FETCHED_AT
    )


async def test_a_list_too_long_for_one_statement_is_loaded(
    db_session: AsyncSession, store: RawStore, monkeypatch: pytest.MonkeyPatch
) -> None:
    response = player_list()
    template = response["elements"][0]
    response["elements"] = [template | {"id": number} for number in range(1, 1312)]
    save_changed_player_list(store, monkeypatch, response)

    await load_players(db_session, store)

    assert len(await stored_players(db_session)) == 1311
