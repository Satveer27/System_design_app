from collections.abc import AsyncIterator
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import delete, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import get_db_session
from app.fpl.bootstrap import parse_bootstrap
from app.fpl.fixtures import parse_fixtures
from app.main import app
from app.models import Club, Fixture, Gameweek, Player, PlayerFixtureStats
from tests.api.test_players import player_row

FIXTURES_DIR = Path(__file__).parents[1] / "fixtures"
BOOTSTRAP = parse_bootstrap((FIXTURES_DIR / "bootstrap_static.json").read_bytes())
FIXTURES = parse_fixtures((FIXTURES_DIR / "fixtures.json").read_bytes())
FETCHED_AT = datetime(2026, 11, 30, 12, 0, tzinfo=UTC)
PLAYER_ID = 1
PLAYED = {1: 2, 20: 9, 29: 9, 36: 2}
FIXTURE_ARSENAL_AWAY_IN_GW14 = 140


def stats_row(player_id: int, fixture_id: int, points: int, minutes: int = 90) -> Any:
    fixture = next(f for f in FIXTURES if f.id == fixture_id)
    return PlayerFixtureStats(
        player_id=player_id,
        fixture_id=fixture_id,
        gameweek_id=fixture.gameweek_id,
        minutes=minutes,
        goals_scored=1,
        assists=2,
        clean_sheets=0,
        goals_conceded=1,
        saves=3,
        bonus=1,
        bps=20 + points,
        expected_goals=Decimal("0.45"),
        expected_assists=Decimal("0.12"),
        expected_goals_conceded=Decimal("0.9"),
        defensive_contribution=0,
        total_points=points,
    )


@pytest.fixture
async def stored_detail(db_session: AsyncSession) -> None:
    """Every club, gameweek, fixture and player of the stored real responses."""
    await db_session.execute(delete(PlayerFixtureStats))
    await db_session.execute(delete(Player))
    await db_session.execute(delete(Fixture))
    await db_session.execute(delete(Gameweek))
    await db_session.execute(delete(Club))
    db_session.add_all(
        Club(**club.model_dump(), fetched_at=FETCHED_AT) for club in BOOTSTRAP.clubs
    )
    db_session.add_all(
        Gameweek(**gameweek.model_dump(), fetched_at=FETCHED_AT)
        for gameweek in BOOTSTRAP.gameweeks
    )
    await db_session.flush()
    db_session.add_all(
        Fixture(**fixture.model_dump(), fetched_at=FETCHED_AT) for fixture in FIXTURES
    )
    db_session.add_all(player_row(source) for source in BOOTSTRAP.players)
    await db_session.flush()
    db_session.add_all(
        stats_row(PLAYER_ID, fixture_id, points)
        for fixture_id, points in PLAYED.items()
    )
    await db_session.flush()


@pytest.fixture
async def detail_client(db_session: AsyncSession) -> AsyncIterator[AsyncClient]:
    app.dependency_overrides[get_db_session] = lambda: db_session
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as http_client:
        yield http_client
    app.dependency_overrides.clear()


async def get_detail(client: AsyncClient, player_id: int = PLAYER_ID) -> dict[str, Any]:
    response = await client.get(f"/api/players/{player_id}")
    assert response.status_code == 200
    body: dict[str, Any] = response.json()
    return body


async def test_detail_returns_the_contract_shape(
    detail_client: AsyncClient, stored_detail: None
) -> None:
    body = await get_detail(detail_client)

    assert body["web_name"] == "Raya"
    assert body["club"] == {"id": 1, "name": "Arsenal", "short_name": "ARS"}
    assert body["total_points"] == 63
    assert body["data_updated_at"] == "2026-11-30T12:00:00Z"
    assert body["season"] == {
        "minutes": 1059,
        "goals": 0,
        "assists": 0,
        "clean_sheets": 7,
        "saves": 25,
        "bonus": 6,
        "bps": 249,
        "expected_goals": 0.0,
        "expected_assists": 0.01,
    }
    assert body["gameweeks"][0] == {
        "gameweek": 1,
        "fixture_id": 1,
        "opponent": {"id": 7, "short_name": "COV"},
        "was_home": True,
        "minutes": 90,
        "total_points": 2,
        "bps": 22,
        "goals": 1,
        "assists": 2,
        "expected_goals": 0.45,
        "expected_assists": 0.12,
    }
    assert body["best_match"]["fixture_id"] == 29
    assert body["worst_match"]["fixture_id"] == 36
    assert body["upcoming"][0] == {
        "gameweek": 13,
        "opponent": {"id": 4, "short_name": "BRE"},
        "was_home": False,
        "difficulty": 4,
        "kickoff_time": body["upcoming"][0]["kickoff_time"],
    }
    assert set(body) >= {"season", "gameweeks", "best_match", "worst_match", "upcoming"}


async def test_gameweeks_are_in_order_with_the_away_opponent(
    detail_client: AsyncClient, stored_detail: None
) -> None:
    body = await get_detail(detail_client)

    assert [g["gameweek"] for g in body["gameweeks"]] == [1, 2, 3, 4]
    away = body["gameweeks"][1]
    assert away["was_home"] is False
    assert away["opponent"]["id"] == 2


async def test_best_and_worst_match_prefer_the_most_recent_on_a_tie(
    detail_client: AsyncClient, stored_detail: None
) -> None:
    body = await get_detail(detail_client)

    assert body["best_match"]["total_points"] == 9
    assert body["best_match"]["gameweek"] == 3
    assert body["worst_match"]["total_points"] == 2
    assert body["worst_match"]["gameweek"] == 4


async def test_a_double_gameweek_has_an_entry_for_each_fixture(
    detail_client: AsyncClient, db_session: AsyncSession, stored_detail: None
) -> None:
    await db_session.execute(
        update(Fixture).where(Fixture.id == 36).values(gameweek_id=3)
    )
    await db_session.execute(
        update(PlayerFixtureStats)
        .where(PlayerFixtureStats.fixture_id == 36)
        .values(gameweek_id=3)
    )
    await db_session.flush()

    body = await get_detail(detail_client)

    assert [(g["gameweek"], g["fixture_id"]) for g in body["gameweeks"]] == [
        (1, 1),
        (2, 20),
        (3, 29),
        (3, 36),
    ]


async def test_a_player_with_no_minutes_has_no_matches(
    detail_client: AsyncClient, db_session: AsyncSession, stored_detail: None
) -> None:
    await db_session.execute(delete(PlayerFixtureStats))
    await db_session.flush()

    body = await get_detail(detail_client)

    assert body["gameweeks"] == []
    assert body["best_match"] is None
    assert body["worst_match"] is None
    assert len(body["upcoming"]) == 5


async def test_a_match_without_minutes_is_listed_with_zero_points(
    detail_client: AsyncClient, db_session: AsyncSession, stored_detail: None
) -> None:
    await db_session.execute(delete(PlayerFixtureStats))
    db_session.add(stats_row(PLAYER_ID, 1, 0, minutes=0))
    await db_session.flush()

    body = await get_detail(detail_client)

    assert [(g["minutes"], g["total_points"]) for g in body["gameweeks"]] == [(0, 0)]
    assert body["best_match"] == body["worst_match"] == body["gameweeks"][0]


async def test_upcoming_is_the_next_five_gameweeks(
    detail_client: AsyncClient, stored_detail: None
) -> None:
    body = await get_detail(detail_client)

    assert [u["gameweek"] for u in body["upcoming"]] == [13, 14, 15, 16, 17]
    assert [u["opponent"]["id"] for u in body["upcoming"]][:3] == [4, 19, 3]
    assert [u["was_home"] for u in body["upcoming"]][:3] == [False, False, True]
    assert [u["difficulty"] for u in body["upcoming"]][:3] == [4, 3, 3]


async def test_a_blank_gameweek_is_an_empty_entry(
    detail_client: AsyncClient, db_session: AsyncSession, stored_detail: None
) -> None:
    await db_session.execute(
        update(Fixture)
        .where(Fixture.id == FIXTURE_ARSENAL_AWAY_IN_GW14)
        .values(gameweek_id=None)
    )
    await db_session.flush()

    body = await get_detail(detail_client)

    assert body["upcoming"][1] == {
        "gameweek": 14,
        "opponent": None,
        "was_home": None,
        "difficulty": None,
        "kickoff_time": None,
    }
    assert len(body["upcoming"]) == 5


async def test_a_double_upcoming_gameweek_has_two_entries(
    detail_client: AsyncClient, db_session: AsyncSession, stored_detail: None
) -> None:
    await db_session.execute(
        update(Fixture)
        .where(Fixture.id == FIXTURE_ARSENAL_AWAY_IN_GW14)
        .values(gameweek_id=13)
    )
    await db_session.flush()

    body = await get_detail(detail_client)

    first_two = body["upcoming"][:2]
    assert [u["gameweek"] for u in first_two] == [13, 13]
    assert {u["opponent"]["id"] for u in first_two} == {4, 19}
    assert body["upcoming"][2] == {
        "gameweek": 14,
        "opponent": None,
        "was_home": None,
        "difficulty": None,
        "kickoff_time": None,
    }


async def test_upcoming_stops_at_the_last_gameweek(
    detail_client: AsyncClient, db_session: AsyncSession, stored_detail: None
) -> None:
    await db_session.execute(update(Gameweek).values(is_next=False))
    await db_session.execute(
        update(Gameweek).where(Gameweek.id == 37).values(is_next=True)
    )
    await db_session.flush()

    body = await get_detail(detail_client)

    assert [u["gameweek"] for u in body["upcoming"]] == [37, 38]


async def test_upcoming_is_empty_without_a_next_gameweek(
    detail_client: AsyncClient, db_session: AsyncSession, stored_detail: None
) -> None:
    await db_session.execute(update(Gameweek).values(is_next=False))
    await db_session.flush()

    body = await get_detail(detail_client)

    assert body["upcoming"] == []


@pytest.mark.parametrize("player_id", [999999, 2**31 - 1])
async def test_unknown_player_is_404(
    detail_client: AsyncClient, stored_detail: None, player_id: int
) -> None:
    response = await detail_client.get(f"/api/players/{player_id}")

    assert response.status_code == 404
    assert response.json() == {"detail": "Player not found"}


@pytest.mark.parametrize(
    "player_id", ["abc", "0", "-1", str(2**31), "99999999999999999999"]
)
async def test_invalid_player_id_is_422(
    detail_client: AsyncClient, stored_detail: None, player_id: str
) -> None:
    response = await detail_client.get(f"/api/players/{player_id}")

    assert response.status_code == 422


async def test_top_is_not_read_as_a_player_id(
    detail_client: AsyncClient, stored_detail: None
) -> None:
    response = await detail_client.get("/api/players/top")

    assert response.status_code == 200
    assert "GK" in response.json()


async def test_openapi_describes_the_player_detail(client: AsyncClient) -> None:
    schema = (await client.get("/openapi.json")).json()["components"]["schemas"]

    assert {"season", "gameweeks", "best_match", "worst_match", "upcoming"} <= set(
        schema["PlayerDetail"]["properties"]
    )
