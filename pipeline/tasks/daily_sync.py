"""Steps of the daily sync. Both responses are saved and checked before any table
changes."""

import asyncio
from collections.abc import Awaitable, Callable

from app.config import S3Settings
from app.db import engine
from app.fpl.client import fetch_bootstrap
from sqlalchemy.ext.asyncio import AsyncSession

from tasks.load_clubs_gameweeks import (
    BOOTSTRAP_ENDPOINT,
    check_player_list,
    load_clubs_gameweeks,
)
from tasks.load_fixtures import load_fixtures, save_fixtures
from tasks.load_players import load_players
from tasks.raw_store import RawStore


def save_player_list(store: RawStore) -> None:
    """Saves the unchanged player list response, then checks its shape."""
    body = fetch_bootstrap()
    store.save(BOOTSTRAP_ENDPOINT, body)
    check_player_list(body)


def save_fixtures_task() -> None:
    save_fixtures(RawStore(S3Settings()))


def run_load(load: Callable[[AsyncSession, RawStore], Awaitable[None]]) -> None:
    """Runs a load with a new database session and the raw store."""

    async def run() -> None:
        async with AsyncSession(engine, expire_on_commit=False) as session:
            await load(session, RawStore(S3Settings()))

    asyncio.run(run())


def save_player_list_task() -> None:
    save_player_list(RawStore(S3Settings()))


def load_clubs_gameweeks_task() -> None:
    run_load(load_clubs_gameweeks)


def load_players_task() -> None:
    run_load(load_players)


def load_fixtures_task() -> None:
    run_load(load_fixtures)
