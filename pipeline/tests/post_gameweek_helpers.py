import json
from decimal import Decimal
from typing import Any

import pytest
from app.models import Fixture, PlayerFixtureStats
from botocore.client import BaseClient
from saved_player_list import FIXTURE
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from tasks import post_gameweek

BUCKET = "test-raw-bucket"
SAVED = FIXTURE.parent
Row = dict[str, Any]

# Real fixture 12 is between clubs 3 and 9 in gameweek 2; clubs 3 and 9 also play
# fixtures 8 and 3 in gameweek 1.
MOVED_FIXTURE = 12
CLUB_3_FIXTURE = 8
CLUB_9_FIXTURE = 3
CLUB_3_PLAYERS = [57, 58]
CLUB_9_PLAYERS = [209, 21]
DOUBLE_PLAYERS = CLUB_3_PLAYERS + CLUB_9_PLAYERS
SINGLE_PLAYERS = [1, 2, 3, 4, 5, 100, 200, 300, 400, 500]
# Played fixture 3 in gameweek 1 for a club they have since left.
CHANGED_CLUB_PLAYER = 237
STAT_FIELDS = [
    "minutes",
    "goals_scored",
    "assists",
    "clean_sheets",
    "goals_conceded",
    "saves",
    "bonus",
    "bps",
    "expected_goals",
    "expected_assists",
    "expected_goals_conceded",
    "defensive_contribution",
    "total_points",
]


def saved_fixtures() -> list[Row]:
    fixtures: list[Row] = json.loads((SAVED / "fixtures.json").read_bytes())
    return fixtures


def saved_live() -> Row:
    live: Row = json.loads((SAVED / "live_gw1.json").read_bytes())
    return live


def saved_element_summary(player_id: int) -> Row:
    summary: Row = json.loads(
        (SAVED / "element_summary" / f"{player_id}.json").read_bytes()
    )
    return summary


def live_of(player_ids: list[int]) -> Row:
    """The saved gameweek 1 response with only the given players."""
    live = saved_live()
    live["elements"] = [e for e in live["elements"] if e["id"] in player_ids]
    return live


def fixture_in(fixtures: list[Row], fixture_id: int) -> Row:
    return next(item for item in fixtures if item["id"] == fixture_id)


class Fpl:
    """Stands in for FPL: serves saved responses and counts the requests."""

    def __init__(self, monkeypatch: pytest.MonkeyPatch) -> None:
        self.fixtures = saved_fixtures()
        self.live = live_of(SINGLE_PLAYERS + DOUBLE_PLAYERS)
        self.live_requests: list[int] = []
        self.element_summary_requests: list[int] = []
        monkeypatch.setattr(post_gameweek, "ELEMENT_SUMMARY_DELAY_SECONDS", 0)
        monkeypatch.setattr(post_gameweek, "fetch_live", self.fetch_live)
        monkeypatch.setattr(
            post_gameweek, "fetch_element_summary", self.fetch_element_summary
        )
        monkeypatch.setattr(
            "tasks.load_fixtures.fetch_fixtures",
            lambda: json.dumps(self.fixtures).encode(),
        )

    def fetch_live(self, gameweek: int) -> bytes:
        self.live_requests.append(gameweek)
        return json.dumps(self.live).encode()

    def fetch_element_summary(self, player_id: int) -> bytes:
        self.element_summary_requests.append(player_id)
        return (SAVED / "element_summary" / f"{player_id}.json").read_bytes()


async def stored_fixtures(session: AsyncSession) -> dict[int, Fixture]:
    session.expire_all()
    return {f.id: f for f in await session.scalars(select(Fixture))}


async def stats_of(session: AsyncSession, player_id: int) -> dict[int, Row]:
    """The player's stored rows by fixture."""
    session.expire_all()
    rows = await session.scalars(
        select(PlayerFixtureStats).where(PlayerFixtureStats.player_id == player_id)
    )
    return {
        row.fixture_id: {field: getattr(row, field) for field in STAT_FIELDS}
        | {"gameweek_id": row.gameweek_id}
        for row in rows
    }


async def row_count(session: AsyncSession) -> int:
    return await session.scalar(select(func.count(PlayerFixtureStats.fixture_id))) or 0


def expected_stats(stats: Row, gameweek_id: int) -> Row:
    return {
        field: Decimal(stats[field]) if "expected" in field else stats[field]
        for field in STAT_FIELDS
    } | {"gameweek_id": gameweek_id}


def keys(s3: BaseClient, prefix: str) -> list[str]:
    listing = s3.list_objects_v2(Bucket=BUCKET, Prefix=prefix)
    return [item["Key"] for item in listing.get("Contents", [])]


def stop_after_gameweek_1(fpl: Fpl) -> None:
    """Only gameweek 1 has started and finished."""
    for item in fpl.fixtures:
        if item["event"] != 1:
            item["started"] = False
            item["finished"] = False


def move_fixture_into_gameweek_1(fpl: Fpl, started: bool, finished: bool) -> None:
    """Fixture 12 is rescheduled into gameweek 1, where clubs 3 and 9 already play,
    and `live` explains it for their players."""
    moved = fixture_in(fpl.fixtures, MOVED_FIXTURE)
    moved["event"] = 1
    moved["started"] = started
    moved["finished"] = finished
    for element in fpl.live["elements"]:
        if element["id"] in DOUBLE_PLAYERS:
            element["explain"].append({"fixture": MOVED_FIXTURE, "stats": []})


def play_moved_fixture_in_gameweek_1(fpl: Fpl) -> None:
    move_fixture_into_gameweek_1(fpl, started=True, finished=True)
