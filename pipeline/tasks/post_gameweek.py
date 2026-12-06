"""Stores player stats for each started fixture every hour until FPL has checked its
gameweek's data."""

import asyncio
import logging
from collections import Counter
from collections.abc import Iterable
from dataclasses import dataclass
from itertools import batched
from typing import Any

from app.fpl.client import fetch_element_summary, fetch_live
from app.fpl.errors import FplShapeError
from app.fpl.live import (
    HistoryRow,
    LivePlayer,
    MatchStats,
    parse_element_summary,
    parse_live,
)
from app.models import Fixture, Gameweek, Player, PlayerFixtureStats
from sqlalchemy import select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from tasks.hourly_sync import run_with_session
from tasks.raw_store import RawStore

log = logging.getLogger(__name__)

LIVE_ENDPOINT = "live"
ELEMENT_SUMMARY_ENDPOINT = "element-summary"
ELEMENT_SUMMARY_DELAY_SECONDS = 0.5
INSERT_BATCH_SIZE = 1000

StatsRow = dict[str, Any]
REPLACED_COLUMNS = [*MatchStats.model_fields, "club_id", "opponent_id", "was_home"]


@dataclass(frozen=True)
class Side:
    """The club a player played for in a fixture, its opponent and the side."""

    club_id: int
    opponent_id: int
    was_home: bool


async def run_post_gameweek(session: AsyncSession, store: RawStore) -> None:
    """Stores the stats of every stored started fixture whose stats are not complete,
    one gameweek at a time."""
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
    flags the finished ones as complete once FPL has checked the gameweek's data,
    then commits. Players not yet stored are skipped and no fixture is flagged
    complete until they are stored."""
    body = fetch_live(gameweek_id)
    store.save(LIVE_ENDPOINT, body, gameweek_id)
    live = parse_live(body)
    double_clubs = await clubs_playing_twice(session, gameweek_id)
    player_clubs = dict(
        (await session.execute(select(Player.id, Player.club_id))).all()
    )
    pending_by_id = {fixture.id: fixture for fixture in pending}
    finished_ids = {fixture.id for fixture in pending if fixture.finished}

    rows: list[StatsRow] = []
    unstored_players: list[int] = []
    for player in live.elements:
        explained = [item.fixture for item in player.explain]
        fixture_ids = [fixture for fixture in explained if fixture in pending_by_id]
        if not fixture_ids:
            continue
        if player.id not in player_clubs:
            unstored_players.append(player.id)
            continue
        fixtures = [pending_by_id[fixture] for fixture in fixture_ids]
        club_id = player_clubs[player.id]
        if plays_twice(club_id, fixtures, double_clubs) or not played_for_club(
            club_id, fixtures
        ):
            rows += await history_rows(
                store, gameweek_id, player.id, pending_by_id, fixture_ids, finished_ids
            )
        else:
            rows.append(single_fixture_row(gameweek_id, player, fixtures, club_id))

    await store_rows(session, rows)
    if unstored_players:
        log.warning("Players not stored, skipped: %s", unstored_players)
    data_checked = await session.scalar(
        select(Gameweek.data_checked).where(Gameweek.id == gameweek_id)
    )
    complete_ids = finished_ids if data_checked and not unstored_players else set()
    await session.execute(
        update(Fixture).where(Fixture.id.in_(complete_ids)).values(stats_complete=True)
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


def played_for_club(club_id: int, fixtures: list[Fixture]) -> bool:
    return any(club_id in (item.home_club_id, item.away_club_id) for item in fixtures)


def plays_twice(club_id: int, fixtures: list[Fixture], double_clubs: set[int]) -> bool:
    """Whether the player's club, or either club of the fixtures if the player's club
    is not in them, has two fixtures in the gameweek."""
    clubs = {
        club for item in fixtures for club in (item.home_club_id, item.away_club_id)
    }
    if club_id in clubs:
        clubs = {club_id}
    return not clubs.isdisjoint(double_clubs)


def single_fixture_row(
    gameweek_id: int,
    player: LivePlayer,
    fixtures: list[Fixture],
    club_id: int,
) -> StatsRow:
    """Returns the row of a player whose club plays the one fixture."""
    if len(fixtures) != 1:
        fixture_ids = [item.id for item in fixtures]
        raise FplShapeError(
            f"Player {player.id} has fixtures {fixture_ids} in gameweek {gameweek_id}, "
            "but their club has one"
        )
    (fixture,) = fixtures
    was_home = fixture.home_club_id == club_id
    opponent_id = fixture.away_club_id if was_home else fixture.home_club_id
    return stats_row(
        player.id,
        fixture.id,
        gameweek_id,
        player.stats,
        Side(club_id, opponent_id, was_home),
    )


async def history_rows(
    store: RawStore,
    gameweek_id: int,
    player_id: int,
    fixtures: dict[int, Fixture],
    fixture_ids: list[int],
    finished_ids: set[int],
) -> list[StatsRow]:
    """Returns one row per fixture from the player's `element-summary` history, which
    has `opponent_team` and `was_home`; the club comes from the fixture. A fixture
    missing from it fails the run if the fixture is finished."""
    await asyncio.sleep(ELEMENT_SUMMARY_DELAY_SECONDS)
    body = fetch_element_summary(player_id)
    store.save(f"{ELEMENT_SUMMARY_ENDPOINT}/{player_id}", body, gameweek_id)
    history = {row.fixture: row for row in parse_element_summary(body).history}
    missing = [fixture for fixture in fixture_ids if fixture not in history]
    if any(fixture in finished_ids for fixture in missing):
        raise FplShapeError(
            f"element-summary of player {player_id} has no row for fixtures {missing}"
        )
    return [
        stats_row(
            player_id,
            fixture,
            gameweek_id,
            history[fixture],
            history_side(history[fixture], fixtures[fixture]),
        )
        for fixture in fixture_ids
        if fixture in history
    ]


def history_side(row: HistoryRow, fixture: Fixture) -> Side:
    club_id = fixture.home_club_id if row.was_home else fixture.away_club_id
    return Side(club_id, row.opponent_team, row.was_home)


def stats_row(
    player_id: int,
    fixture_id: int,
    gameweek_id: int,
    stats: MatchStats,
    side: Side,
) -> StatsRow:
    return {
        "player_id": player_id,
        "fixture_id": fixture_id,
        "gameweek_id": gameweek_id,
        "club_id": side.club_id,
        "opponent_id": side.opponent_id,
        "was_home": side.was_home,
    } | stats.model_dump(include=set(MatchStats.model_fields))


async def store_rows(session: AsyncSession, rows: Iterable[StatsRow]) -> None:
    """Inserts the rows, replacing the stats of rows that already exist."""
    for batch in batched(rows, INSERT_BATCH_SIZE, strict=False):
        statement = insert(PlayerFixtureStats).values(batch)
        updated = {name: statement.excluded[name] for name in REPLACED_COLUMNS}
        await session.execute(
            statement.on_conflict_do_update(
                index_elements=["player_id", "fixture_id"], set_=updated
            )
        )


def run_post_gameweek_task() -> None:
    run_with_session(run_post_gameweek)
