"""Fetches FPL's fixtures and loads them from the latest saved response."""

from app.fpl.client import fetch_fixtures
from app.fpl.errors import FplShapeError
from app.fpl.fixtures import parse_fixtures
from app.models import Fixture
from sqlalchemy.ext.asyncio import AsyncSession

from tasks.load_clubs_gameweeks import upsert
from tasks.raw_store import RawStore

FIXTURES_ENDPOINT = "fixtures"
FIXTURE_COUNT = 380


def save_fixtures(store: RawStore) -> None:
    """Saves the unchanged fixtures response, then checks its shape."""
    body = fetch_fixtures()
    store.save(FIXTURES_ENDPOINT, body)
    check_fixtures(body)


def check_fixtures(body: bytes) -> None:
    fixtures = parse_fixtures(body)
    if len(fixtures) != FIXTURE_COUNT:
        raise FplShapeError(
            f"FPL fixtures has {len(fixtures)} fixtures, expected {FIXTURE_COUNT}"
        )


async def load_fixtures(session: AsyncSession, store: RawStore) -> None:
    """Inserts or updates every fixture, then commits. Clubs and gameweeks must
    already be loaded."""
    response = store.read_latest(FIXTURES_ENDPOINT)
    check_fixtures(response.body)
    rows = [fixture.model_dump() for fixture in parse_fixtures(response.body)]
    await upsert(session, Fixture, rows, response.fetched_at)
    await session.commit()
