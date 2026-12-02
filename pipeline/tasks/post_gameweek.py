"""Stores player stats for each started fixture every hour until it finishes."""

import time
from collections import Counter, defaultdict
from collections.abc import Iterable
from itertools import batched
from typing import Any

from app.fpl.client import fetch_element_summary, fetch_live
from app.fpl.errors import FplError, FplShapeError
from app.fpl.live import MatchStats, parse_element_summary, parse_live
from app.models import Fixture, Player, PlayerFixtureStats
from sqlalchemy import select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from tasks.daily_sync import run_with_session
from tasks.load_fixtures import load_fixtures, save_fixtures
from tasks.raw_store import RawStore

LIVE_ENDPOINT = "live"
ELEMENT_SUMMARY_ENDPOINT = "element-summary"
ELEMENT_SUMMARY_DELAY_SECONDS = 0.5
INSERT_BATCH_SIZE = 1000

StatsRow = dict[str, Any]


async def run_post_gameweek(session: AsyncSession, store: RawStore) -> None:
    """Refreshes the fixtures, then stores the stats of every started fixture whose
    stats are not complete, one gameweek at a time."""
    save_fixtures(store)
    await load_fixtures(session, store)
    pending = list(
        await session.scalars(
            select(Fixture)
            .where(Fixture.started.is_(True), Fixture.stats_complete.is_(False))
            .order_by(Fixture.id)
        )
    )
    gameweek_ids = {
        fixture.gameweek_id for fixture in pending if fixture.gameweek_id is not None
    }
    for gameweek_id in sorted(gameweek_ids):
        in_gameweek = [item for item in pending if item.gameweek_id == gameweek_id]
        await store_gameweek(session, store, gameweek_id, in_gameweek)


async def store_gameweek(
    session: AsyncSession,
    store: RawStore,
    gameweek_id: int,
    pending: list[Fixture],
) -> None:
    """Saves the gameweek's live response, stores the rows of the pending fixtures,
    flags the finished ones as complete, then commits."""
    body = fetch_live(gameweek_id)
    store.save(LIVE_ENDPOINT, body, gameweek_id)
    live = parse_live(body)
    double_clubs = await clubs_playing_twice(session, gameweek_id)
    player_clubs = dict(
        (await session.execute(select(Player.id, Player.club_id))).all()
    )
    club_fixtures = pending_fixture_ids_by_club(pending)
    pending_ids = {fixture.id for fixture in pending}

    rows: list[StatsRow] = []
    for player in live.elements:
        if not any(item.fixture in pending_ids for item in player.explain):
            continue
        if player.id not in player_clubs:
            raise FplError(f"Player {player.id} is not stored")
        club_id = player_clubs[player.id]
        fixture_ids = club_fixtures.get(club_id)
        if not fixture_ids:
            raise FplError(f"Player {player.id} has a fixture their club does not")
        if club_id in double_clubs:
            rows += double_gameweek_rows(store, gameweek_id, player.id, fixture_ids)
        else:
            rows.append(stats_row(player.id, fixture_ids[0], gameweek_id, player.stats))

    await store_rows(session, rows)
    finished_ids = [fixture.id for fixture in pending if fixture.finished]
    await session.execute(
        update(Fixture).where(Fixture.id.in_(finished_ids)).values(stats_complete=True)
    )
    await session.commit()


async def clubs_playing_twice(session: AsyncSession, gameweek_id: int) -> set[int]:
    """Clubs with two or more fixtures in the gameweek."""
    clubs = await session.execute(
        select(Fixture.home_club_id, Fixture.away_club_id).where(
            Fixture.gameweek_id == gameweek_id
        )
    )
    played = Counter(club for fixture in clubs for club in fixture)
    return {club for club, count in played.items() if count > 1}


def double_gameweek_rows(
    store: RawStore, gameweek_id: int, player_id: int, fixture_ids: list[int]
) -> list[StatsRow]:
    """`live` adds a double gameweek player's fixtures together, so each fixture's
    stats come from the player's `element-summary`."""
    time.sleep(ELEMENT_SUMMARY_DELAY_SECONDS)
    body = fetch_element_summary(player_id)
    store.save(f"{ELEMENT_SUMMARY_ENDPOINT}/{player_id}", body, gameweek_id)
    history = {row.fixture: row for row in parse_element_summary(body).history}
    missing = [fixture for fixture in fixture_ids if fixture not in history]
    if missing:
        raise FplShapeError(
            f"element-summary of player {player_id} has no row for fixtures {missing}"
        )
    return [
        stats_row(player_id, fixture, gameweek_id, history[fixture])
        for fixture in fixture_ids
    ]


def pending_fixture_ids_by_club(pending: list[Fixture]) -> dict[int, list[int]]:
    by_club: dict[int, list[int]] = defaultdict(list)
    for fixture in pending:
        by_club[fixture.home_club_id].append(fixture.id)
        by_club[fixture.away_club_id].append(fixture.id)
    return by_club


def stats_row(
    player_id: int, fixture_id: int, gameweek_id: int, stats: MatchStats
) -> StatsRow:
    return {
        "player_id": player_id,
        "fixture_id": fixture_id,
        "gameweek_id": gameweek_id,
    } | stats.model_dump(include=set(MatchStats.model_fields))


async def store_rows(session: AsyncSession, rows: Iterable[StatsRow]) -> None:
    """Inserts the rows, replacing the stats of rows that already exist."""
    for batch in batched(rows, INSERT_BATCH_SIZE, strict=False):
        statement = insert(PlayerFixtureStats).values(batch)
        updated = {name: statement.excluded[name] for name in MatchStats.model_fields}
        await session.execute(
            statement.on_conflict_do_update(
                index_elements=["player_id", "fixture_id"], set_=updated
            )
        )


def run_post_gameweek_task() -> None:
    run_with_session(run_post_gameweek)
