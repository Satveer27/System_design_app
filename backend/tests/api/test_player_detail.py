from collections.abc import AsyncIterator
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import delete, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import get_db_session
from app.fpl.bootstrap import parse_bootstrap
from app.fpl.fixtures import parse_fixtures
from app.fpl.live import HistoryRow, parse_element_summary
from app.main import app
from app.models import Club, Fixture, Gameweek, Player, PlayerFixtureStats
from app.schemas.players import PlayerSummary
from tests.api.test_players import player_row

FIXTURES_DIR = Path(__file__).parents[1] / "fixtures"
BOOTSTRAP = parse_bootstrap((FIXTURES_DIR / "bootstrap_static.json").read_bytes())
FIXTURES = parse_fixtures((FIXTURES_DIR / "fixtures.json").read_bytes())
FETCHED_AT = datetime(2026, 11, 30, 12, 0, tzinfo=UTC)
PLAYER_ID = 57
NEVER_PLAYED_ID = 58
BENCHED_ID = 21
CLUB_ID = 3
FIXTURE_IN_GW6 = 53
FIXTURE_IN_GW7 = 61
FIXTURE_IN_GW9 = 82
FIXTURE_IN_GW14 = 132
UNSTARTED_FIXTURE = 122
DETAIL_KEYS = set(PlayerSummary.model_fields) | {
    "season",
    "gameweeks",
    "best_match",
    "worst_match",
    "upcoming",
    "data_updated_at",
}
BLANK = {
    "opponent": None,
    "was_home": None,
    "difficulty": None,
    "kickoff_time": None,
}


def history_of(player_id: int) -> list[HistoryRow]:
    raw = (FIXTURES_DIR / "element_summary" / f"{player_id}.json").read_bytes()
    return parse_element_summary(raw).history


def stats_rows(player_id: int) -> list[PlayerFixtureStats]:
    started = {f.id: f for f in FIXTURES if f.started}
    return [
        PlayerFixtureStats(
            player_id=player_id,
            fixture_id=row.fixture,
            gameweek_id=started[row.fixture].gameweek_id,
            club_id=(
                started[row.fixture].home_club_id
                if row.was_home
                else started[row.fixture].away_club_id
            ),
            opponent_id=row.opponent_team,
            **row.model_dump(exclude={"fixture", "opponent_team"}),
        )
        for row in history_of(player_id)
        if row.fixture in started
    ]


@pytest.fixture
async def stored_detail(db_session: AsyncSession) -> None:
    """The stored real clubs, gameweeks, fixtures and players, with the real match
    history, up to the started fixtures, of players 57, 58 and 21."""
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
        stats_rows(PLAYER_ID) + stats_rows(NEVER_PLAYED_ID) + stats_rows(BENCHED_ID)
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


def expected_match(
    gameweek: int,
    fixture_id: int,
    opponent: tuple[int, int, str],
    was_home: bool,
    minutes: int,
    points: int,
    bps: int,
) -> dict[str, Any]:
    return {
        "gameweek": gameweek,
        "fixture_id": fixture_id,
        "opponent": {"id": opponent[0], "code": opponent[1], "short_name": opponent[2]},
        "was_home": was_home,
        "minutes": minutes,
        "total_points": points,
        "bps": bps,
        "goals": 0,
        "assists": 0,
        "expected_goals": 0.0,
        "expected_assists": 0.0,
    }


async def test_detail_returns_the_contract_shape(
    detail_client: AsyncClient, stored_detail: None
) -> None:
    body = await get_detail(detail_client)

    assert set(body) == DETAIL_KEYS
    assert body["web_name"] == "Petrović"
    assert body["club"]["id"] == CLUB_ID
    assert body["club"]["code"] == 91
    assert body["code"] == 457569
    assert body["total_points"] == 38
    assert body["data_updated_at"] == "2026-11-30T12:00:00Z"
    assert body["season"] == {
        "minutes": 1080,
        "goals": 0,
        "assists": 0,
        "clean_sheets": 4,
        "saves": 20,
        "bonus": 0,
        "bps": 152,
        "expected_goals": 0.0,
        "expected_assists": 0.0,
    }
    assert body["gameweeks"][0] == expected_match(
        1, 8, (15, 43, "MCI"), False, 90, 2, 13
    )
    assert body["best_match"] == expected_match(8, 79, (16, 1, "MUN"), False, 90, 7, 27)
    assert body["worst_match"] == expected_match(6, 53, (6, 8, "CHE"), False, 90, 0, -8)
    assert body["upcoming"][0] == {
        "gameweek": 13,
        "opponent": {"id": 5, "code": 36, "short_name": "BHA"},
        "was_home": True,
        "difficulty": 4,
        "kickoff_time": "2026-12-02T20:15:00Z",
    }


async def test_gameweeks_follow_the_real_history_in_order(
    detail_client: AsyncClient, stored_detail: None
) -> None:
    body = await get_detail(detail_client)

    expected = [
        (row.fixture, row.total_points)
        for row in history_of(PLAYER_ID)
        if row.fixture != UNSTARTED_FIXTURE
    ]
    assert [(g["fixture_id"], g["total_points"]) for g in body["gameweeks"]] == expected
    assert [g["gameweek"] for g in body["gameweeks"]] == list(range(1, 13))
    assert body["gameweeks"][1]["was_home"] is True


async def test_best_and_worst_match_prefer_the_most_recent_on_a_tie(
    detail_client: AsyncClient, db_session: AsyncSession, stored_detail: None
) -> None:
    await db_session.execute(
        update(PlayerFixtureStats)
        .where(PlayerFixtureStats.fixture_id == FIXTURE_IN_GW9)
        .values(total_points=7)
    )
    await db_session.execute(
        update(PlayerFixtureStats)
        .where(PlayerFixtureStats.fixture_id == FIXTURE_IN_GW7)
        .values(total_points=0)
    )
    await db_session.flush()

    body = await get_detail(detail_client)

    assert body["best_match"]["gameweek"] == 9
    assert body["worst_match"]["gameweek"] == 7


async def test_matches_with_few_or_no_minutes_are_listed_and_only_played_ones_count(
    detail_client: AsyncClient, stored_detail: None
) -> None:
    body = await get_detail(detail_client, BENCHED_ID)

    assert [g["minutes"] for g in body["gameweeks"]].count(0) == 10
    assert body["worst_match"]["gameweek"] == 7
    assert body["best_match"]["gameweek"] == 11


async def test_a_player_who_never_played_has_matches_but_no_best_or_worst(
    detail_client: AsyncClient, stored_detail: None
) -> None:
    body = await get_detail(detail_client, NEVER_PLAYED_ID)

    assert len(body["gameweeks"]) == 12
    assert {g["minutes"] for g in body["gameweeks"]} == {0}
    assert body["best_match"] is None
    assert body["worst_match"] is None


async def test_a_double_gameweek_has_an_entry_for_each_fixture(
    detail_client: AsyncClient, db_session: AsyncSession, stored_detail: None
) -> None:
    await db_session.execute(
        update(Fixture).where(Fixture.id == FIXTURE_IN_GW6).values(gameweek_id=5)
    )
    await db_session.execute(
        update(PlayerFixtureStats)
        .where(PlayerFixtureStats.fixture_id == FIXTURE_IN_GW6)
        .values(gameweek_id=5)
    )
    await db_session.flush()

    body = await get_detail(detail_client)

    assert [(g["gameweek"], g["fixture_id"]) for g in body["gameweeks"]][3:6] == [
        (4, 32),
        (5, 49),
        (5, 53),
    ]


async def test_upcoming_is_the_next_five_gameweeks(
    detail_client: AsyncClient, stored_detail: None
) -> None:
    body = await get_detail(detail_client)

    assert [u["gameweek"] for u in body["upcoming"]] == [13, 14, 15, 16, 17]
    assert [u["opponent"]["id"] for u in body["upcoming"]][:4] == [5, 11, 1, 7]
    assert [u["was_home"] for u in body["upcoming"]][:4] == [True, True, False, True]
    assert [u["difficulty"] for u in body["upcoming"]][:4] == [4, 2, 5, 2]


async def test_a_blank_gameweek_is_an_empty_entry(
    detail_client: AsyncClient, db_session: AsyncSession, stored_detail: None
) -> None:
    await db_session.execute(
        update(Fixture).where(Fixture.id == FIXTURE_IN_GW14).values(gameweek_id=None)
    )
    await db_session.flush()

    body = await get_detail(detail_client)

    assert body["upcoming"][1] == {"gameweek": 14, **BLANK}
    assert len(body["upcoming"]) == 5


async def test_a_double_upcoming_gameweek_has_two_entries(
    detail_client: AsyncClient, db_session: AsyncSession, stored_detail: None
) -> None:
    await db_session.execute(
        update(Fixture).where(Fixture.id == FIXTURE_IN_GW14).values(gameweek_id=13)
    )
    await db_session.flush()

    body = await get_detail(detail_client)

    assert [(u["gameweek"], u["opponent"]["id"]) for u in body["upcoming"][:2]] == [
        (13, 5),
        (13, 11),
    ]
    assert body["upcoming"][2] == {"gameweek": 14, **BLANK}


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
    assert response.json() == {"detail": "Player not found", "code": "player_not_found"}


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
    assert set(response.json()) == {"GK", "DEF", "MID", "FWD", "data_updated_at"}


async def test_openapi_describes_the_player_detail(client: AsyncClient) -> None:
    schema = (await client.get("/openapi.json")).json()["components"]["schemas"]

    assert set(schema["PlayerDetail"]["properties"]) == DETAIL_KEYS


async def test_match_opponent_and_side_come_from_the_stored_row_not_the_current_club(
    detail_client: AsyncClient, db_session: AsyncSession, stored_detail: None
) -> None:
    other_club = 20
    await db_session.execute(
        update(PlayerFixtureStats)
        .where(
            PlayerFixtureStats.player_id == PLAYER_ID,
            PlayerFixtureStats.fixture_id == FIXTURE_IN_GW6,
        )
        .values(club_id=other_club, opponent_id=other_club, was_home=True)
    )
    await db_session.flush()

    body = await get_detail(detail_client)

    match = next(g for g in body["gameweeks"] if g["fixture_id"] == FIXTURE_IN_GW6)
    assert match["opponent"]["id"] == other_club
    assert match["was_home"] is True
