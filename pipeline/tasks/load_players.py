"""Loads players from the latest saved player list."""

from datetime import datetime
from decimal import Decimal
from typing import Any

from app.fpl.bootstrap import Player as FplPlayer
from app.fpl.bootstrap import parse_bootstrap
from app.fpl.errors import FplShapeError
from app.models import Player
from sqlalchemy import update
from sqlalchemy.ext.asyncio import AsyncSession

from tasks.load_clubs_gameweeks import BOOTSTRAP_ENDPOINT, upsert
from tasks.raw_store import RawStore

TENTHS_PER_MILLION = 10
UNAVAILABLE_STATUS = "u"


async def load_players(session: AsyncSession, store: RawStore) -> None:
    """Inserts or updates every listed player, then commits.

    Stored players missing from the list are marked unavailable. Clubs must already
    be loaded.
    """
    response = store.read_latest(BOOTSTRAP_ENDPOINT)
    players = parse_bootstrap(response.body).players
    if not players:
        raise FplShapeError("FPL player list has no players")
    await upsert(
        session, Player, [player_row(player) for player in players], response.fetched_at
    )
    await mark_unlisted_unavailable(
        session, [player.id for player in players], response.fetched_at
    )
    await session.commit()


def player_row(player: FplPlayer) -> dict[str, Any]:
    row = player.model_dump()
    row["price"] = Decimal(row.pop("now_cost")) / TENTHS_PER_MILLION
    row["ownership_pct"] = row.pop("selected_by_percent")
    row["fpl_expected_points_next"] = row.pop("ep_next")
    return row


async def mark_unlisted_unavailable(
    session: AsyncSession, listed_ids: list[int], fetched_at: datetime
) -> None:
    await session.execute(
        update(Player)
        .where(Player.id.not_in(listed_ids))
        .values(status=UNAVAILABLE_STATUS, fetched_at=fetched_at)
    )
