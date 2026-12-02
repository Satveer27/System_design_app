"""Loads the stats of every finished fixture of the season that is not stored yet."""

from app.models import Fixture
from sqlalchemy.ext.asyncio import AsyncSession

from tasks.daily_sync import run_with_session
from tasks.load_fixtures import load_fixtures, save_fixtures
from tasks.post_gameweek import store_pending_gameweeks
from tasks.raw_store import RawStore


async def run_backfill(session: AsyncSession, store: RawStore) -> None:
    """Refreshes the fixtures, then stores the stats of every finished fixture whose
    stats are not complete, saving each gameweek's raw response first."""
    save_fixtures(store)
    await load_fixtures(session, store)
    await store_pending_gameweeks(
        session, store, Fixture.finished.is_(True), Fixture.stats_complete.is_(False)
    )


def run_backfill_task() -> None:
    run_with_session(run_backfill)
