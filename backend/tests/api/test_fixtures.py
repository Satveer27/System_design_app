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
from app.main import app
from app.models import Club, Fixture, Gameweek, Player

FIXTURES_DIR = Path(__file__).parents[1] / "fixtures"
BOOTSTRAP = parse_bootstrap((FIXTURES_DIR / "bootstrap_static.json").read_bytes())
FIXTURES = parse_fixtures((FIXTURES_DIR / "fixtures.json").read_bytes())
FETCHED_AT = datetime(2026, 11, 30, 12, 0, tzinfo=UTC)
NEXT_GAMEWEEK = next(gameweek for gameweek in BOOTSTRAP.gameweeks if gameweek.is_next)


@pytest.fixture
async def stored_fixtures(db_session: AsyncSession) -> list[Fixture]:
    """Every club, gameweek and fixture of the stored real responses."""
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
    rows = [
        Fixture(**fixture.model_dump(), fetched_at=FETCHED_AT) for fixture in FIXTURES
    ]
    db_session.add_all(rows)
    await db_session.flush()
    return rows


@pytest.fixture
async def fixtures_client(db_session: AsyncSession) -> AsyncIterator[AsyncClient]:
    app.dependency_overrides[get_db_session] = lambda: db_session
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as http_client:
        yield http_client
    app.dependency_overrides.clear()


async def get_json(client: AsyncClient, url: str, **params: Any) -> dict[str, Any]:
    response = await client.get(url, params=params)
    assert response.status_code == 200
    body: dict[str, Any] = response.json()
    return body


def cell(body: dict[str, Any], short_name: str, gameweek: int) -> dict[str, Any]:
    club = next(c for c in body["clubs"] if c["club"]["short_name"] == short_name)
    found: dict[str, Any] = next(c for c in club["cells"] if c["gameweek"] == gameweek)
    return found


def first_fixture() -> Any:
    return min((f for f in FIXTURES if f.gameweek_id == 1), key=lambda f: f.id)


async def test_difficulty_returns_the_contract_shape(
    fixtures_client: AsyncClient, stored_fixtures: list[Fixture]
) -> None:
    fixture = first_fixture()
    body = await get_json(
        fixtures_client, "/api/fixtures/difficulty", from_gameweek=1, count=1
    )

    home = next(c for c in body["clubs"] if c["club"]["id"] == fixture.home_club_id)
    away_club = next(c for c in BOOTSTRAP.clubs if c.id == fixture.away_club_id)
    assert body["gameweeks"] == [1]
    assert body["data_updated_at"] == "2026-11-30T12:00:00Z"
    assert len(body["clubs"]) == len(BOOTSTRAP.clubs)
    assert home["cells"] == [
        {
            "gameweek": 1,
            "fixtures": [
                {
                    "opponent": {
                        "id": away_club.id,
                        "short_name": away_club.short_name,
                    },
                    "was_home": True,
                    "difficulty": fixture.home_difficulty,
                }
            ],
        }
    ]


async def test_difficulty_defaults_to_five_gameweeks_from_the_next(
    fixtures_client: AsyncClient, stored_fixtures: list[Fixture]
) -> None:
    body = await get_json(fixtures_client, "/api/fixtures/difficulty")

    first = NEXT_GAMEWEEK.id
    assert body["gameweeks"] == list(range(first, first + 5))


async def test_difficulty_stops_at_gameweek_38(
    fixtures_client: AsyncClient, stored_fixtures: list[Fixture]
) -> None:
    body = await get_json(
        fixtures_client, "/api/fixtures/difficulty", from_gameweek=37, count=5
    )

    assert body["gameweeks"] == [37, 38]


async def test_difficulty_gives_a_blank_gameweek_an_empty_cell(
    fixtures_client: AsyncClient,
    db_session: AsyncSession,
    stored_fixtures: list[Fixture],
) -> None:
    moved = next(f for f in stored_fixtures if f.id == first_fixture().id)
    moved.gameweek_id = 2
    await db_session.flush()

    body = await get_json(
        fixtures_client, "/api/fixtures/difficulty", from_gameweek=1, count=2
    )

    home = next(c for c in BOOTSTRAP.clubs if c.id == moved.home_club_id)
    assert cell(body, home.short_name, 1) == {"gameweek": 1, "fixtures": []}


async def test_difficulty_gives_a_double_gameweek_two_fixtures(
    fixtures_client: AsyncClient,
    db_session: AsyncSession,
    stored_fixtures: list[Fixture],
) -> None:
    moved = next(f for f in stored_fixtures if f.id == first_fixture().id)
    moved.gameweek_id = 2
    await db_session.flush()

    body = await get_json(
        fixtures_client, "/api/fixtures/difficulty", from_gameweek=1, count=2
    )

    home = next(c for c in BOOTSTRAP.clubs if c.id == moved.home_club_id)
    fixtures = cell(body, home.short_name, 2)["fixtures"]
    clubs = {c.id: c.short_name for c in BOOTSTRAP.clubs}
    original = next(
        f
        for f in FIXTURES
        if f.gameweek_id == 2 and moved.home_club_id in (f.home_club_id, f.away_club_id)
    )
    original_opponent = (
        original.away_club_id
        if original.home_club_id == moved.home_club_id
        else original.home_club_id
    )
    assert [f["opponent"]["short_name"] for f in fixtures] == [
        clubs[moved.away_club_id],
        clubs[original_opponent],
    ]


@pytest.mark.parametrize(
    "params",
    [{"from_gameweek": 0}, {"from_gameweek": 39}, {"count": 0}, {"count": 39}],
)
async def test_difficulty_rejects_values_out_of_range(
    fixtures_client: AsyncClient, params: dict[str, int]
) -> None:
    response = await fixtures_client.get("/api/fixtures/difficulty", params=params)

    assert response.status_code == 422


async def test_gameweek_fixtures_return_the_contract_shape(
    fixtures_client: AsyncClient, stored_fixtures: list[Fixture]
) -> None:
    fixture = first_fixture()
    body = await get_json(fixtures_client, "/api/fixtures", gameweek=1)

    gameweek = next(g for g in BOOTSTRAP.gameweeks if g.id == 1)
    clubs = {c.id: c.short_name for c in BOOTSTRAP.clubs}
    assert body["gameweek"] == 1
    assert body["deadline_time"] == gameweek.deadline_time.isoformat().replace(
        "+00:00", "Z"
    )
    assert body["data_updated_at"] == "2026-11-30T12:00:00Z"
    assert len(body["fixtures"]) == 10
    assert [f for f in body["fixtures"] if f["id"] == fixture.id] == [
        {
            "id": fixture.id,
            "kickoff_time": "2026-08-21T19:00:00Z",
            "home": {
                "id": fixture.home_club_id,
                "short_name": clubs[fixture.home_club_id],
            },
            "away": {
                "id": fixture.away_club_id,
                "short_name": clubs[fixture.away_club_id],
            },
            "home_score": fixture.home_score,
            "away_score": fixture.away_score,
            "started": fixture.started,
            "finished": fixture.finished,
            "home_difficulty": fixture.home_difficulty,
            "away_difficulty": fixture.away_difficulty,
        }
    ]


async def test_gameweek_fixtures_default_to_the_next_gameweek(
    fixtures_client: AsyncClient, stored_fixtures: list[Fixture]
) -> None:
    body = await get_json(fixtures_client, "/api/fixtures")

    assert body["gameweek"] == NEXT_GAMEWEEK.id


async def test_gameweek_without_fixtures_is_empty(
    fixtures_client: AsyncClient,
    db_session: AsyncSession,
    stored_fixtures: list[Fixture],
) -> None:
    await db_session.execute(delete(Fixture).where(Fixture.gameweek_id == 1))

    body = await get_json(fixtures_client, "/api/fixtures", gameweek=1)

    assert body["fixtures"] == []


@pytest.mark.parametrize("gameweek", [0, 39])
async def test_gameweek_fixtures_reject_a_gameweek_out_of_range(
    fixtures_client: AsyncClient, gameweek: int
) -> None:
    response = await fixtures_client.get("/api/fixtures", params={"gameweek": gameweek})

    assert response.status_code == 422


async def test_unstored_gameweek_is_not_found(
    fixtures_client: AsyncClient,
    db_session: AsyncSession,
    stored_fixtures: list[Fixture],
) -> None:
    await db_session.execute(delete(Fixture).where(Fixture.gameweek_id == 38))
    await db_session.execute(delete(Gameweek).where(Gameweek.id == 38))

    response = await fixtures_client.get("/api/fixtures", params={"gameweek": 38})

    assert response.status_code == 404
    assert response.json() == {"detail": "Gameweek not found"}


@pytest.mark.parametrize("path", ["/api/fixtures", "/api/fixtures/difficulty"])
async def test_missing_next_gameweek_is_not_found(
    fixtures_client: AsyncClient,
    db_session: AsyncSession,
    stored_fixtures: list[Fixture],
    path: str,
) -> None:
    await db_session.execute(update(Gameweek).values(is_next=False))

    response = await fixtures_client.get(path)

    assert response.status_code == 404
    assert response.json() == {"detail": "Gameweek not found"}
