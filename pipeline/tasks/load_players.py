"""Loads players from the latest saved player list."""

from datetime import datetime
from decimal import Decimal
from typing import Any

from app.fpl.bootstrap import Player as FplPlayer
from app.fpl.bootstrap import parse_bootstrap
from app.fpl.errors import FplShapeError
from app.models import Player
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from tasks.load_clubs_gameweeks import BOOTSTRAP_ENDPOINT, upsert
from tasks.raw_store import RawStore

TENTHS_PER_MILLION = 10
UNAVAILABLE_STATUS = "u"
MINIMUM_LISTED_PERCENT = 85


async def load_players(session: AsyncSession, store: RawStore) -> None:
    """Inserts or updates every listed player, then commits.

    Stored players missing from the list are marked unavailable. A list with under
    85% of the available stored players is rejected. Clubs must already be loaded.
    """
    response = store.read_latest(BOOTSTRAP_ENDPOINT)
    players = parse_bootstrap(response.body).players
    listed_ids = [player.id for player in players]
    await check_enough_players_listed(session, set(listed_ids))
    await upsert(
        session, Player, [player_row(player) for player in players], response.fetched_at
    )
    await mark_unlisted_unavailable(session, listed_ids, response.fetched_at)
    await session.commit()


async def check_enough_players_listed(
    session: AsyncSession, listed_ids: set[int]
) -> None:
    available_ids = set(
        await session.scalars(
            select(Player.id).where(Player.status != UNAVAILABLE_STATUS)
        )
    )
    listed_count = len(available_ids & listed_ids)
    if listed_count * 100 < len(available_ids) * MINIMUM_LISTED_PERCENT:
        raise FplShapeError(
            f"FPL player list has only {listed_count} of {len(available_ids)} "
            "available players"
        )


def player_row(player: FplPlayer) -> dict[str, Any]:
    row = player.model_dump()
    now_cost = row.pop("now_cost")
    start_cost = now_cost - row.pop("cost_change_start")
    row["price"] = Decimal(now_cost) / TENTHS_PER_MILLION
    row["start_price"] = Decimal(start_cost) / TENTHS_PER_MILLION
    row["ownership_pct"] = row.pop("selected_by_percent")
    row["fpl_expected_points_next"] = row.pop("ep_next")
    return row


async def mark_unlisted_unavailable(
    session: AsyncSession, listed_ids: list[int], fetched_at: datetime
) -> None:
    await session.execute(
        update(Player)
        .where(Player.id.not_in(listed_ids))
        .values(
            status=UNAVAILABLE_STATUS,
            chance_of_playing_next_round=None,
            fpl_expected_points_next=None,
            fetched_at=fetched_at,
        )
    )
