"""Loads clubs and gameweeks from the latest saved player list."""

from collections.abc import Sequence
from datetime import datetime
from itertools import batched
from typing import Any

from app.fpl.bootstrap import Bootstrap, parse_bootstrap
from app.fpl.errors import FplShapeError
from app.models import Club, Fixture, Gameweek, Player
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from tasks.raw_store import RawStore

BOOTSTRAP_ENDPOINT = "bootstrap-static"
CLUB_COUNT = 20
UPSERT_BATCH_SIZE = 1000


async def load_clubs_gameweeks(session: AsyncSession, store: RawStore) -> None:
    """Inserts or updates every club and gameweek, then commits."""
    response = store.read_latest(BOOTSTRAP_ENDPOINT)
    bootstrap = check_player_list(response.body)
    await upsert(
        session,
        Club,
        [item.model_dump() for item in bootstrap.clubs],
        response.fetched_at,
    )
    await upsert(
        session,
        Gameweek,
        [item.model_dump() for item in bootstrap.gameweeks],
        response.fetched_at,
    )
    await session.commit()


def check_player_list(body: bytes) -> Bootstrap:
    """Parses the player list and rejects one without 20 clubs, gameweeks or players."""
    bootstrap = parse_bootstrap(body)
    if len(bootstrap.clubs) != CLUB_COUNT:
        raise FplShapeError(
            f"FPL player list has {len(bootstrap.clubs)} clubs, expected {CLUB_COUNT}"
        )
    if not bootstrap.gameweeks:
        raise FplShapeError("FPL player list has no gameweeks")
    if not bootstrap.players:
        raise FplShapeError("FPL player list has no players")
    return bootstrap


async def upsert(
    session: AsyncSession,
    model: type[Club | Fixture | Gameweek | Player],
    rows: Sequence[dict[str, Any]],
    fetched_at: datetime,
) -> None:
    """Inserts or updates the rows in batches, without committing."""
    for batch in batched(rows, UPSERT_BATCH_SIZE, strict=False):
        statement = insert(model).values(
            [row | {"fetched_at": fetched_at} for row in batch]
        )
        updated = {
            column.name: statement.excluded[column.name]
            for column in model.__table__.columns
            if not column.primary_key
        }
        await session.execute(
            statement.on_conflict_do_update(index_elements=[model.id], set_=updated)
        )
