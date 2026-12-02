from collections.abc import AsyncIterator
from datetime import UTC, datetime
from pathlib import Path

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import delete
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
