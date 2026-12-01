"""Loads clubs and gameweeks from the latest saved player list."""

from collections.abc import Sequence
from datetime import datetime

from app.fpl.bootstrap import parse_bootstrap
from app.fpl.errors import FplShapeError
from app.models import Club, Gameweek
from pydantic import BaseModel
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from tasks.raw_store import RawStore

BOOTSTRAP_ENDPOINT = "bootstrap-static"
CLUB_COUNT = 20


async def load_clubs_gameweeks(session: AsyncSession, store: RawStore) -> None:
    """Inserts or updates every club and gameweek, then commits."""
    response = store.read_latest(BOOTSTRAP_ENDPOINT)
    bootstrap = parse_bootstrap(response.body)
    if len(bootstrap.clubs) != CLUB_COUNT:
        raise FplShapeError(
            f"FPL player list has {len(bootstrap.clubs)} clubs, expected {CLUB_COUNT}"
        )
    if not bootstrap.gameweeks:
        raise FplShapeError("FPL player list has no gameweeks")
    await upsert(session, Club, bootstrap.clubs, response.fetched_at)
    await upsert(session, Gameweek, bootstrap.gameweeks, response.fetched_at)
    await session.commit()


async def upsert(
    session: AsyncSession,
    model: type[Club | Gameweek],
    items: Sequence[BaseModel],
    fetched_at: datetime,
) -> None:
    statement = insert(model).values(
        [item.model_dump() | {"fetched_at": fetched_at} for item in items]
    )
    updated = {
        column.name: statement.excluded[column.name]
        for column in model.__table__.columns
        if not column.primary_key
    }
    await session.execute(
        statement.on_conflict_do_update(index_elements=[model.id], set_=updated)
    )
