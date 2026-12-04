"""Steps of the hourly sync. The player list is saved and its shape checks are run,
including the one against stored players, before any table changes."""

import asyncio
from collections.abc import Awaitable, Callable

from app.config import S3Settings
from app.db import engine
from app.fpl.bootstrap import parse_bootstrap
from app.fpl.client import fetch_bootstrap
from sqlalchemy.ext.asyncio import AsyncSession

from tasks.load_clubs_gameweeks import (
    BOOTSTRAP_ENDPOINT,
    check_player_list,
    load_clubs_gameweeks,
)
from tasks.load_fixtures import load_fixtures, save_fixtures
from tasks.load_players import check_enough_players_listed, load_players
from tasks.pre_deadline import run_pre_deadline
from tasks.raw_store import RawStore, utc_now


def save_player_list(store: RawStore) -> None:
    """Saves the unchanged player list response, then checks its shape."""
    body = fetch_bootstrap()
    store.save(BOOTSTRAP_ENDPOINT, body)
    check_player_list(body)


async def check_stored_players(session: AsyncSession, store: RawStore) -> None:
    """Rejects a saved player list that drops too many stored players."""
    body = store.read_latest(BOOTSTRAP_ENDPOINT).body
    players = parse_bootstrap(body).players
    await check_enough_players_listed(session, {player.id for player in players})


async def save_expected_points(session: AsyncSession, store: RawStore) -> None:
    await run_pre_deadline(session, store, utc_now())


def run_with_session(
    step: Callable[[AsyncSession, RawStore], Awaitable[None]],
) -> None:
    """Runs a step with a new database session and the raw store."""

    async def run() -> None:
        try:
            async with AsyncSession(engine, expire_on_commit=False) as session:
                await step(session, RawStore(S3Settings()))
        finally:
            await engine.dispose()

    asyncio.run(run())


def save_player_list_task() -> None:
    save_player_list(RawStore(S3Settings()))


def check_stored_players_task() -> None:
    run_with_session(check_stored_players)


def load_clubs_gameweeks_task() -> None:
    run_with_session(load_clubs_gameweeks)


def load_players_task() -> None:
    run_with_session(load_players)


def save_expected_points_task() -> None:
    run_with_session(save_expected_points)


def save_fixtures_task() -> None:
    save_fixtures(RawStore(S3Settings()))


def load_fixtures_task() -> None:
    run_with_session(load_fixtures)
