from collections.abc import AsyncIterator
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import delete
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import get_db_session
from app.fpl.bootstrap import Position, parse_bootstrap
from app.main import app
from app.models import Club, Player

BOOTSTRAP = parse_bootstrap(
    (Path(__file__).parents[1] / "fixtures" / "bootstrap_static.json").read_bytes()
)
FETCHED_AT = datetime(2026, 11, 30, 12, 0, tzinfo=UTC)
POSITION_CODES = {
    Position.GOALKEEPER: "GK",
    Position.DEFENDER: "DEF",
    Position.MIDFIELDER: "MID",
    Position.FORWARD: "FWD",
}
SORT_VALUES = {
    "total_points": lambda p: p["total_points"],
    "form": lambda p: p["form"],
    "price": lambda p: p["price"],
    "ownership_pct": lambda p: p["ownership_pct"],
    "expected_goals": lambda p: p["expected_goals"],
    "expected_assists": lambda p: p["expected_assists"],
    "fpl_expected_points_next": lambda p: p["fpl_expected_points_next"],
    "goals_scored": lambda p: p["goals_scored"],
    "assists": lambda p: p["assists"],
    "goal_involvements": lambda p: p["goals_scored"] + p["assists"],
    "clean_sheets": lambda p: p["clean_sheets"],
    "goals_conceded": lambda p: p["goals_conceded"],
    "saves": lambda p: p["saves"],
    "bonus": lambda p: p["bonus"],
    "minutes": lambda p: p["minutes"],
    "bps": lambda p: p["bps"],
}


def player_row(source: Any) -> Player:
    return Player(
        **source.model_dump(
            exclude={"now_cost", "cost_change_start", "selected_by_percent", "ep_next"},
        ),
        price=Decimal(source.now_cost) / 10,
        start_price=Decimal(source.now_cost - source.cost_change_start) / 10,
        ownership_pct=Decimal(str(source.selected_by_percent)),
        fpl_expected_points_next=(
            None if source.ep_next is None else Decimal(str(source.ep_next))
        ),
        fetched_at=FETCHED_AT,
    )


@pytest.fixture
async def stored_players(db_session: AsyncSession) -> list[Player]:
    """Every club and player of the stored real response."""
    await db_session.execute(delete(Player))
    await db_session.execute(delete(Club))
    db_session.add_all(
        Club(**club.model_dump(), fetched_at=FETCHED_AT) for club in BOOTSTRAP.clubs
    )
    await db_session.flush()
    players = [player_row(source) for source in BOOTSTRAP.players]
    db_session.add_all(players)
    await db_session.flush()
    return players


@pytest.fixture
async def players_client(db_session: AsyncSession) -> AsyncIterator[AsyncClient]:
    async def session_override() -> AsyncIterator[AsyncSession]:
        yield db_session

    app.dependency_overrides[get_db_session] = session_override
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as http_client:
        yield http_client
    app.dependency_overrides.clear()


async def get_list(client: AsyncClient, **params: Any) -> dict[str, Any]:
    response = await client.get("/api/players", params=params)
    assert response.status_code == 200
    body: dict[str, Any] = response.json()
    return body


async def test_list_returns_the_contract_shape(
    players_client: AsyncClient, stored_players: list[Player]
) -> None:
    body = await get_list(players_client, club_id=1, position="GK", limit=100)

    assert body["data_updated_at"] == "2026-11-30T12:00:00Z"
    assert [item for item in body["items"] if item["id"] == 1] == [
        {
            "id": 1,
            "code": 154561,
            "web_name": "Raya",
            "first_name": "David",
            "second_name": "Raya Martín",
            "club": {"id": 1, "code": 3, "name": "Arsenal", "short_name": "ARS"},
            "position": "GK",
            "price": 6.2,
            "total_points": 63,
            "form": 3.5,
            "ownership_pct": 42.5,
            "expected_goals": 0.0,
            "expected_assists": 0.01,
            "goals_scored": 0,
            "assists": 0,
            "clean_sheets": 7,
            "goals_conceded": 9,
            "saves": 25,
            "bonus": 6,
            "minutes": 1059,
            "bps": 249,
            "status": "available",
            "news": "",
            "chance_of_playing_next_round": 100,
            "fpl_expected_points_next": 3.5,
        }
    ]


async def test_list_defaults_to_fifty_players_by_total_points(
    players_client: AsyncClient, stored_players: list[Player]
) -> None:
    body = await get_list(players_client)

    points = [item["total_points"] for item in body["items"]]
    assert len(points) == 50
    assert body["total"] == len(BOOTSTRAP.players)
    assert points == sorted(points, reverse=True)


@pytest.mark.parametrize("code", ["GK", "DEF", "MID", "FWD"])
async def test_list_filters_by_position(
    players_client: AsyncClient, stored_players: list[Player], code: str
) -> None:
    expected = [p for p in stored_players if POSITION_CODES[p.position] == code]

    body = await get_list(players_client, position=code, limit=100)

    assert body["total"] == len(expected)
    assert {item["position"] for item in body["items"]} == {code}


async def test_list_filters_by_club(
    players_client: AsyncClient, stored_players: list[Player]
) -> None:
    expected = [p for p in stored_players if p.club_id == 3]

    body = await get_list(players_client, club_id=3, limit=100)

    assert body["total"] == len(expected)
    assert {item["club"]["id"] for item in body["items"]} == {3}


async def test_list_filters_by_maximum_price(
    players_client: AsyncClient, stored_players: list[Player]
) -> None:
    expected = [p for p in stored_players if p.price <= Decimal("5.0")]

    body = await get_list(players_client, max_price=5.0, limit=100)

    assert body["total"] == len(expected)
    assert all(item["price"] <= 5.0 for item in body["items"])
    assert any(item["price"] == 5.0 for item in body["items"])


@pytest.mark.parametrize("text", ["raya", "RAYA", "avid", "ya"])
async def test_search_ignores_case_and_matches_any_part_of_a_name(
    players_client: AsyncClient, stored_players: list[Player], text: str
) -> None:
    body = await get_list(players_client, q=text, limit=100)

    assert 1 in [item["id"] for item in body["items"]]


async def test_search_treats_wildcards_as_plain_text(
    players_client: AsyncClient, stored_players: list[Player]
) -> None:
    body = await get_list(players_client, q="%")

    assert body == {"items": [], "total": 0, "data_updated_at": "2026-11-30T12:00:00Z"}


async def test_filters_combine(
    players_client: AsyncClient, stored_players: list[Player]
) -> None:
    expected = [
        p
        for p in stored_players
        if p.club_id == 1 and POSITION_CODES[p.position] == "DEF" and p.price <= 6
    ]

    body = await get_list(
        players_client, club_id=1, position="DEF", max_price=6, limit=100
    )

    assert body["total"] == len(expected)
    assert len(expected) > 0


@pytest.mark.parametrize("sort", list(SORT_VALUES))
@pytest.mark.parametrize("order", ["asc", "desc"])
async def test_list_sorts_by_every_value(
    players_client: AsyncClient,
    stored_players: list[Player],
    sort: str,
    order: str,
) -> None:
    body = await get_list(players_client, sort=sort, order=order, limit=100)

    values = [SORT_VALUES[sort](item) for item in body["items"]]
    assert values == sorted(values, reverse=order == "desc")


@pytest.mark.parametrize("order", ["asc", "desc"])
async def test_empty_expected_points_sort_last(
    players_client: AsyncClient,
    db_session: AsyncSession,
    stored_players: list[Player],
    order: str,
) -> None:
    stored_players[0].fpl_expected_points_next = None
    await db_session.flush()

    last_page = await get_list(
        players_client,
        sort="fpl_expected_points_next",
        order=order,
        limit=1,
        offset=len(stored_players) - 1,
    )
    assert last_page["items"][0]["fpl_expected_points_next"] is None


async def test_ties_are_ordered_by_id(
    players_client: AsyncClient, stored_players: list[Player]
) -> None:
    body = await get_list(players_client, sort="total_points", limit=100)

    ranked = [(-item["total_points"], item["id"]) for item in body["items"]]
    assert ranked == sorted(ranked)


async def test_pages_follow_each_other_and_total_stays_the_same(
    players_client: AsyncClient, stored_players: list[Player]
) -> None:
    everything = await get_list(players_client, limit=100)
    second_page = await get_list(players_client, limit=10, offset=10)

    assert second_page["items"] == everything["items"][10:20]
    assert second_page["total"] == len(stored_players)


async def test_offset_past_the_end_returns_no_items(
    players_client: AsyncClient, stored_players: list[Player]
) -> None:
    body = await get_list(players_client, offset=100_000)

    assert body["items"] == []
    assert body["total"] == len(stored_players)


@pytest.mark.parametrize(
    ("letter", "status"),
    [
        ("a", "available"),
        ("d", "doubtful"),
        ("i", "injured"),
        ("s", "suspended"),
        ("u", "unavailable"),
        ("n", "unavailable"),
    ],
)
async def test_status_letters_map_to_contract_values(
    players_client: AsyncClient,
    db_session: AsyncSession,
    stored_players: list[Player],
    letter: str,
    status: str,
) -> None:
    stored_players[0].status = letter
    await db_session.flush()

    body = await get_list(players_client, club_id=1, position="GK", limit=100)

    assert [i["status"] for i in body["items"] if i["id"] == 1] == [status]


async def test_unavailable_players_are_in_the_list(
    players_client: AsyncClient, stored_players: list[Player]
) -> None:
    departed = [p for p in stored_players if p.status == "u"]

    body = await get_list(players_client, club_id=departed[0].club_id, limit=100)

    assert departed[0].id in [item["id"] for item in body["items"]]


async def test_ids_return_only_those_players_with_the_list_shape(
    players_client: AsyncClient, stored_players: list[Player]
) -> None:
    everything = await get_list(players_client, limit=100)
    chosen = [everything["items"][i] for i in (0, 7, 30)]

    body = await get_list(players_client, ids=[item["id"] for item in chosen])

    assert body.keys() == everything.keys()
    assert body["total"] == 3
    assert body["items"] == chosen


async def test_ids_that_are_not_stored_are_left_out(
    players_client: AsyncClient, stored_players: list[Player]
) -> None:
    body = await get_list(players_client, ids=[stored_players[0].id, 2**31 - 1])

    assert [item["id"] for item in body["items"]] == [stored_players[0].id]
    assert body["total"] == 1


async def test_a_repeated_id_returns_the_player_once(
    players_client: AsyncClient, stored_players: list[Player]
) -> None:
    body = await get_list(players_client, ids=[stored_players[0].id] * 2)

    assert body["total"] == 1


async def test_ids_combine_with_the_filters(
    players_client: AsyncClient, stored_players: list[Player]
) -> None:
    goalkeeper = next(p for p in stored_players if p.position == Position.GOALKEEPER)
    defender = next(p for p in stored_players if p.position == Position.DEFENDER)

    body = await get_list(
        players_client, ids=[goalkeeper.id, defender.id], position="GK"
    )

    assert [item["id"] for item in body["items"]] == [goalkeeper.id]


async def test_the_maximum_number_of_ids_is_allowed(
    players_client: AsyncClient, stored_players: list[Player]
) -> None:
    body = await get_list(players_client, ids=[p.id for p in stored_players[:100]])

    assert body["total"] == 100
    assert len(body["items"]) == 50


@pytest.mark.parametrize("ids", [list(range(1, 102)), [0], [-1], [2**31], ["x"], [""]])
async def test_invalid_ids_are_422(players_client: AsyncClient, ids: list[Any]) -> None:
    response = await players_client.get("/api/players", params={"ids": ids})

    assert response.status_code == 422


@pytest.mark.parametrize(
    "params",
    [
        {"position": "STR"},
        {"position": "gk"},
        {"club_id": "arsenal"},
        {"club_id": 0},
        {"club_id": 2**31},
        {"club_id": 99999999999999999999},
        {"max_price": "1e400"},
        {"max_price": "1000"},
        {"max_price": "NaN"},
        {"offset": 2**31},
        {"offset": 99999999999999999999},
        {"max_price": "cheap"},
        {"max_price": -1},
        {"q": ""},
        {"q": "x" * 51},
        {"sort": "goals"},
        {"order": "up"},
        {"limit": 0},
        {"limit": 101},
        {"limit": "many"},
        {"offset": -1},
    ],
)
async def test_list_rejects_invalid_values(
    players_client: AsyncClient, params: dict[str, Any]
) -> None:
    response = await players_client.get("/api/players", params=params)

    assert response.status_code == 422


async def test_data_updated_at_is_the_latest_fetch_whatever_the_filters(
    players_client: AsyncClient,
    db_session: AsyncSession,
    stored_players: list[Player],
) -> None:
    stored_players[-1].fetched_at = datetime(2026, 12, 1, 8, 30, tzinfo=UTC)
    await db_session.flush()

    body = await get_list(players_client, club_id=1)

    assert body["data_updated_at"] == "2026-12-01T08:30:00Z"


async def test_without_players_the_list_is_empty_and_not_dated(
    players_client: AsyncClient, db_session: AsyncSession
) -> None:
    await db_session.execute(delete(Player))

    body = await get_list(players_client)

    assert body == {"items": [], "total": 0, "data_updated_at": None}


async def get_top(client: AsyncClient, **params: Any) -> dict[str, Any]:
    response = await client.get("/api/players/top", params=params)
    assert response.status_code == 200
    body: dict[str, Any] = response.json()
    return body


async def test_top_returns_five_per_position_by_total_points(
    players_client: AsyncClient, stored_players: list[Player]
) -> None:
    body = await get_top(players_client)

    assert list(body) == ["GK", "DEF", "MID", "FWD", "data_updated_at"]
    assert body["data_updated_at"] == "2026-11-30T12:00:00Z"
    for code in ["GK", "DEF", "MID", "FWD"]:
        items = body[code]
        assert len(items) == 5
        assert {item["position"] for item in items} == {code}
        points = [item["total_points"] for item in items]
        assert points == sorted(points, reverse=True)


async def test_top_players_carry_their_own_and_their_club_code(
    players_client: AsyncClient, stored_players: list[Player]
) -> None:
    body = await get_top(players_client)

    source = {player.id: player for player in BOOTSTRAP.players}
    club_codes = {club.id: club.code for club in BOOTSTRAP.clubs}
    items = body["GK"] + body["DEF"] + body["MID"] + body["FWD"]
    assert len(items) == 20
    for item in items:
        assert item["code"] == source[item["id"]].code
        assert item["club"]["code"] == club_codes[item["club"]["id"]]


async def test_top_matches_the_best_available_players(
    players_client: AsyncClient, stored_players: list[Player]
) -> None:
    body = await get_top(players_client, limit=10)

    for code in ["GK", "DEF", "MID", "FWD"]:
        best = sorted(
            (
                p
                for p in stored_players
                if POSITION_CODES[p.position] == code and p.status not in "un"
            ),
            key=lambda p: (-p.total_points, p.id),
        )[:10]
        assert [item["id"] for item in body[code]] == [p.id for p in best]


async def test_top_by_form_orders_by_form(
    players_client: AsyncClient, stored_players: list[Player]
) -> None:
    body = await get_top(players_client, by="form", limit=10)

    for code in ["GK", "DEF", "MID", "FWD"]:
        forms = [item["form"] for item in body[code]]
        assert len(forms) == 10
        assert forms == sorted(forms, reverse=True)


@pytest.mark.parametrize("by", ["total_points", "form"])
async def test_top_leaves_out_unavailable_players_but_keeps_injured_ones(
    players_client: AsyncClient,
    db_session: AsyncSession,
    stored_players: list[Player],
    by: str,
) -> None:
    leader = max(
        (p for p in stored_players if p.position is Position.FORWARD),
        key=lambda p: (getattr(p, by), -p.id),
    )
    leader.status = "i"
    await db_session.flush()
    assert leader.id in [p["id"] for p in (await get_top(players_client, by=by))["FWD"]]

    for letter in "un":
        leader.status = letter
        await db_session.flush()
        top = await get_top(players_client, by=by)
        assert leader.id not in [p["id"] for p in top["FWD"]]


async def test_top_with_fewer_players_than_the_limit_returns_them(
    players_client: AsyncClient,
    db_session: AsyncSession,
    stored_players: list[Player],
) -> None:
    await db_session.execute(
        delete(Player).where(Player.position != Position.GOALKEEPER)
    )

    body = await get_top(players_client)

    assert body["DEF"] == [] and body["MID"] == [] and body["FWD"] == []
    assert len(body["GK"]) == 5


@pytest.mark.parametrize(
    "params", [{"limit": 7}, {"limit": 0}, {"limit": "all"}, {"by": "price"}]
)
async def test_top_rejects_invalid_values(
    players_client: AsyncClient, params: dict[str, Any]
) -> None:
    response = await players_client.get("/api/players/top", params=params)

    assert response.status_code == 422


async def test_openapi_describes_the_player_list(client: AsyncClient) -> None:
    schema = (await client.get("/openapi.json")).json()["components"]["schemas"]

    assert set(schema["PlayerList"]["properties"]) == {
        "items",
        "total",
        "data_updated_at",
    }
    assert set(schema["TopPlayers"]["properties"]) == {
        "GK",
        "DEF",
        "MID",
        "FWD",
        "data_updated_at",
    }
