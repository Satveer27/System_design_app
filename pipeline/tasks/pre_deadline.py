"""Saves FPL's expected points about an hour before each gameweek deadline."""

import asyncio
from datetime import datetime, timedelta

from app.config import S3Settings
from app.db import engine
from app.fpl.bootstrap import Bootstrap
from app.fpl.client import fetch_bootstrap
from app.fpl.errors import FplError
from app.models import Club, ExpectedPointsSnapshot, Gameweek, Player
from sqlalchemy import exists, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from tasks.alerts import send_alert
from tasks.load_clubs_gameweeks import (
    BOOTSTRAP_ENDPOINT,
    check_player_list,
    upsert,
)
from tasks.load_players import player_row
from tasks.raw_store import RawStore, utc_now

SNAPSHOT_LEAD = timedelta(hours=1)
CHECK_INTERVAL = timedelta(hours=1)


async def run_pre_deadline(
    session: AsyncSession, store: RawStore, now: datetime
) -> None:
    """Saves the player list and refreshes the stored gameweeks from it. Saves the
    snapshot if the next deadline is within an hour and none exists yet, and alerts
    for a deadline that passed since the last hourly check without one."""
    body = fetch_bootstrap()
    store.save(BOOTSTRAP_ENDPOINT, body)
    bootstrap = check_player_list(body)
    await upsert(
        session, Gameweek, [item.model_dump() for item in bootstrap.gameweeks], now
    )
    await session.commit()
    upcoming = await session.scalar(
        select(Gameweek)
        .where(Gameweek.deadline_time > now)
        .order_by(Gameweek.deadline_time)
        .limit(1)
    )
    if (
        upcoming is not None
        and upcoming.deadline_time - now <= SNAPSHOT_LEAD
        and not await has_snapshot(session, upcoming.id)
    ):
        await save_snapshot(session, store, body, bootstrap, upcoming.id, now)
    await alert_missed_snapshots(session, now)


async def has_snapshot(session: AsyncSession, gameweek_id: int) -> bool:
    return bool(
        await session.scalar(
            select(exists().where(ExpectedPointsSnapshot.gameweek_id == gameweek_id))
        )
    )


async def save_snapshot(
    session: AsyncSession,
    store: RawStore,
    body: bytes,
    bootstrap: Bootstrap,
    gameweek_id: int,
    now: datetime,
) -> None:
    """Saves the player list for the gameweek, loads its clubs and players, stores
    each player's expected points, price, club and position, then commits."""
    store.save(BOOTSTRAP_ENDPOINT, body, gameweek_id)
    check_next_gameweek(bootstrap, gameweek_id)
    players = [player_row(player) for player in bootstrap.players]
    await upsert(session, Club, [club.model_dump() for club in bootstrap.clubs], now)
    await upsert(session, Player, players, now)
    rows = [
        {
            "player_id": player["id"],
            "gameweek_id": gameweek_id,
            "expected_points": player["fpl_expected_points_next"],
            "price": player["price"],
            "club_id": player["club_id"],
            "position": player["position"],
            "saved_at": now,
        }
        for player in players
    ]
    await session.execute(
        insert(ExpectedPointsSnapshot).values(rows).on_conflict_do_nothing()
    )
    await session.commit()


def check_next_gameweek(bootstrap: Bootstrap, gameweek_id: int) -> None:
    next_ids = [gameweek.id for gameweek in bootstrap.gameweeks if gameweek.is_next]
    if next_ids != [gameweek_id]:
        raise FplError(
            f"FPL expected points are for gameweek {next_ids}, not {gameweek_id}"
        )


async def alert_missed_snapshots(session: AsyncSession, now: datetime) -> None:
    missed = await session.scalars(
        select(Gameweek.id)
        .where(
            Gameweek.deadline_time <= now,
            Gameweek.deadline_time > now - CHECK_INTERVAL,
            ~exists().where(ExpectedPointsSnapshot.gameweek_id == Gameweek.id),
        )
        .order_by(Gameweek.id)
    )
    for gameweek_id in missed:
        send_alert(
            f"No expected points saved before the deadline of gameweek {gameweek_id}"
        )


def run_pre_deadline_task() -> None:
    async def run() -> None:
        try:
            async with AsyncSession(engine, expire_on_commit=False) as session:
                await run_pre_deadline(session, RawStore(S3Settings()), utc_now())
        finally:
            await engine.dispose()

    asyncio.run(run())
