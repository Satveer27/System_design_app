import json
from decimal import Decimal
from typing import Any

import pytest
from app.fpl.errors import FplShapeError
from app.models import Fixture, Gameweek, Player, PlayerFixtureStats
from botocore.client import BaseClient
from conftest import BUCKET
from saved_player_list import FIXTURE, LATER, save_player_list
from sqlalchemy import delete, func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from tasks import post_gameweek
from tasks.load_clubs_gameweeks import load_clubs_gameweeks
from tasks.load_fixtures import load_fixtures, save_fixtures
from tasks.load_players import load_players
from tasks.post_gameweek import run_post_gameweek
from tasks.raw_store import RawStore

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
MODEL_STATS = [
    "starts",
    "threat",
    "creativity",
    "influence",
    "yellow_cards",
    "red_cards",
]
STAT_FIELDS += MODEL_STATS
DECIMAL_FIELDS = {
    "expected_goals",
    "expected_assists",
    "expected_goals_conceded",
    "threat",
    "creativity",
    "influence",
}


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
        self.fixtures_requests = 0
        self.live_requests: list[int] = []
        self.element_summary_requests: list[int] = []
        monkeypatch.setattr(post_gameweek, "ELEMENT_SUMMARY_DELAY_SECONDS", 0)
        monkeypatch.setattr(post_gameweek, "fetch_live", self.fetch_live)
        monkeypatch.setattr(
            post_gameweek, "fetch_element_summary", self.fetch_element_summary
        )
        monkeypatch.setattr("tasks.load_fixtures.fetch_fixtures", self.fetch_fixtures)

    def fetch_fixtures(self) -> bytes:
        self.fixtures_requests += 1
        return json.dumps(self.fixtures).encode()

    def fetch_live(self, gameweek: int) -> bytes:
        self.live_requests.append(gameweek)
        return json.dumps(self.live).encode()

    def fetch_element_summary(self, player_id: int) -> bytes:
        self.element_summary_requests.append(player_id)
        return (SAVED / "element_summary" / f"{player_id}.json").read_bytes()


@pytest.fixture
def fpl(monkeypatch: pytest.MonkeyPatch) -> Fpl:
    return Fpl(monkeypatch)


@pytest.fixture(autouse=True)
async def players_loaded(
    db_session: AsyncSession, store: RawStore, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Clubs, gameweeks and the players used in the tests are stored."""
    save_player_list(store, monkeypatch, FIXTURE.read_bytes())
    await load_clubs_gameweeks(db_session, store)
    await load_players(db_session, store)
    kept = SINGLE_PLAYERS + DOUBLE_PLAYERS + [CHANGED_CLUB_PLAYER]
    await db_session.execute(delete(Player).where(Player.id.not_in(kept)))


async def run_after_hourly_sync(session: AsyncSession, store: RawStore) -> None:
    """Loads FPL's fixtures as the hourly sync does, then runs the job."""
    save_fixtures(store)
    await load_fixtures(session, store)
    await run_post_gameweek(session, store)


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
        field: Decimal(stats[field]) if field in DECIMAL_FIELDS else stats[field]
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


async def test_single_fixture_players_get_the_stats_from_live(
    db_session: AsyncSession, store: RawStore, fpl: Fpl
) -> None:
    stop_after_gameweek_1(fpl)

    await run_after_hourly_sync(db_session, store)

    for element in fpl.live["elements"]:
        if element["id"] in DOUBLE_PLAYERS:
            continue
        fixture_id = element["explain"][0]["fixture"]
        assert await stats_of(db_session, element["id"]) == {
            fixture_id: expected_stats(element["stats"], 1)
        }
    assert fpl.live_requests == [1]


async def test_saves_the_live_response_before_storing_rows(
    db_session: AsyncSession, store: RawStore, s3: BaseClient, fpl: Fpl
) -> None:
    stop_after_gameweek_1(fpl)

    await run_after_hourly_sync(db_session, store)

    (key,) = keys(s3, "live/gw1/")
    saved = s3.get_object(Bucket=BUCKET, Key=key)["Body"].read()
    assert json.loads(saved) == fpl.live


async def test_a_double_gameweek_gives_a_row_for_each_fixture(
    db_session: AsyncSession, store: RawStore, s3: BaseClient, fpl: Fpl
) -> None:
    stop_after_gameweek_1(fpl)
    play_moved_fixture_in_gameweek_1(fpl)

    await run_after_hourly_sync(db_session, store)

    for player_id, own_fixture in [
        (57, CLUB_3_FIXTURE),
        (58, CLUB_3_FIXTURE),
        (209, CLUB_9_FIXTURE),
        (21, CLUB_9_FIXTURE),
    ]:
        history = {
            row["fixture"]: row for row in saved_element_summary(player_id)["history"]
        }
        assert await stats_of(db_session, player_id) == {
            fixture: expected_stats(history[fixture], 1)
            for fixture in (own_fixture, MOVED_FIXTURE)
        }
    assert sorted(fpl.element_summary_requests) == sorted(DOUBLE_PLAYERS)
    assert fpl.live_requests == [1]
    assert len(keys(s3, "element-summary/57/gw1/")) == 1


async def test_double_gameweek_rows_do_not_use_the_combined_live_stats(
    db_session: AsyncSession, store: RawStore, fpl: Fpl
) -> None:
    stop_after_gameweek_1(fpl)
    play_moved_fixture_in_gameweek_1(fpl)
    for element in fpl.live["elements"]:
        if element["id"] == 57:
            element["stats"]["total_points"] = 99

    await run_after_hourly_sync(db_session, store)

    points = {row["total_points"] for row in (await stats_of(db_session, 57)).values()}
    assert 99 not in points


async def test_only_started_fixtures_of_a_double_gameweek_are_stored(
    db_session: AsyncSession, store: RawStore, fpl: Fpl
) -> None:
    stop_after_gameweek_1(fpl)
    move_fixture_into_gameweek_1(fpl, started=False, finished=False)

    await run_after_hourly_sync(db_session, store)

    assert list(await stats_of(db_session, 57)) == [CLUB_3_FIXTURE]
    assert (await stored_fixtures(db_session))[MOVED_FIXTURE].stats_complete is False


async def test_a_blank_gameweek_gives_no_rows(
    db_session: AsyncSession, store: RawStore, fpl: Fpl
) -> None:
    stop_after_gameweek_1(fpl)
    fixture_in(fpl.fixtures, CLUB_3_FIXTURE)["event"] = None

    await run_after_hourly_sync(db_session, store)

    assert await stats_of(db_session, 57) == {}
    assert await stats_of(db_session, 58) == {}
    assert len(await stats_of(db_session, 1)) == 1


async def test_a_double_gameweek_in_the_stored_fixtures_is_found_before_it_is_played(
    db_session: AsyncSession, store: RawStore, fpl: Fpl
) -> None:
    stop_after_gameweek_1(fpl)
    move_fixture_into_gameweek_1(fpl, started=False, finished=False)

    await run_after_hourly_sync(db_session, store)

    assert sorted(fpl.element_summary_requests) == sorted(DOUBLE_PLAYERS)


async def test_started_fixtures_are_stored_and_not_flagged_until_finished(
    db_session: AsyncSession, store: RawStore, fpl: Fpl
) -> None:
    stop_after_gameweek_1(fpl)
    for item in fpl.fixtures:
        if item["id"] == CLUB_9_FIXTURE:
            item["finished"] = False

    await run_after_hourly_sync(db_session, store)

    fixtures = await stored_fixtures(db_session)
    assert fixtures[CLUB_9_FIXTURE].stats_complete is False
    assert fixtures[CLUB_3_FIXTURE].stats_complete is True
    assert len(await stats_of(db_session, 209)) == 1


async def test_a_later_run_replaces_the_stats_of_an_unfinished_fixture(
    db_session: AsyncSession, store: RawStore, fpl: Fpl
) -> None:
    stop_after_gameweek_1(fpl)
    fixture_in(fpl.fixtures, CLUB_9_FIXTURE)["finished"] = False
    await run_after_hourly_sync(db_session, store)
    element = next(e for e in fpl.live["elements"] if e["id"] == 209)
    element["stats"]["total_points"] += 3
    fixture_in(fpl.fixtures, CLUB_9_FIXTURE)["finished"] = True

    await run_after_hourly_sync(db_session, store)

    fixture_id = element["explain"][0]["fixture"]
    assert (await stats_of(db_session, 209))[fixture_id]["total_points"] == element[
        "stats"
    ]["total_points"]
    assert (await stored_fixtures(db_session))[CLUB_9_FIXTURE].stats_complete is True


async def set_data_checked(session: AsyncSession, checked: bool) -> None:
    await session.execute(update(Gameweek).values(data_checked=checked))


async def test_a_finished_fixture_is_not_complete_until_the_gameweek_is_checked(
    db_session: AsyncSession, store: RawStore, fpl: Fpl
) -> None:
    stop_after_gameweek_1(fpl)
    await set_data_checked(db_session, False)

    await run_after_hourly_sync(db_session, store)

    fixtures = await stored_fixtures(db_session)
    assert fixtures[CLUB_9_FIXTURE].finished is True
    assert fixtures[CLUB_9_FIXTURE].stats_complete is False
    assert len(await stats_of(db_session, 209)) == 1


async def test_a_correction_after_the_fixture_finished_is_stored(
    db_session: AsyncSession, store: RawStore, fpl: Fpl
) -> None:
    stop_after_gameweek_1(fpl)
    await set_data_checked(db_session, False)
    await run_after_hourly_sync(db_session, store)
    element = next(e for e in fpl.live["elements"] if e["id"] == 1)
    element["stats"]["bonus"] += 1
    element["stats"]["total_points"] += 1

    await run_after_hourly_sync(db_session, store)

    (stored,) = (await stats_of(db_session, 1)).values()
    assert stored["bonus"] == element["stats"]["bonus"]
    assert stored["total_points"] == element["stats"]["total_points"]
    assert fpl.live_requests == [1, 1]


def correct_model_stats(stats: Row) -> None:
    stats["starts"] = 1 - stats["starts"]
    stats["threat"] = "12.0"
    stats["creativity"] = "34.5"
    stats["influence"] = "56.8"
    stats["yellow_cards"] = 1
    stats["red_cards"] = 1


async def test_corrected_model_stats_replace_the_stored_ones(
    db_session: AsyncSession, store: RawStore, fpl: Fpl
) -> None:
    stop_after_gameweek_1(fpl)
    await set_data_checked(db_session, False)
    await run_after_hourly_sync(db_session, store)
    element = next(e for e in fpl.live["elements"] if e["id"] == 1)
    correct_model_stats(element["stats"])

    await run_after_hourly_sync(db_session, store)

    fixture_id = element["explain"][0]["fixture"]
    assert await stats_of(db_session, 1) == {
        fixture_id: expected_stats(element["stats"], 1)
    }


async def test_corrected_double_gameweek_stats_replace_the_stored_ones(
    db_session: AsyncSession,
    store: RawStore,
    fpl: Fpl,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    stop_after_gameweek_1(fpl)
    play_moved_fixture_in_gameweek_1(fpl)
    await set_data_checked(db_session, False)
    await run_after_hourly_sync(db_session, store)
    summary = saved_element_summary(57)
    history = {row["fixture"]: row for row in summary["history"]}
    correct_model_stats(history[MOVED_FIXTURE])
    monkeypatch.setattr(
        post_gameweek,
        "fetch_element_summary",
        lambda player_id: (
            json.dumps(summary).encode()
            if player_id == 57
            else (SAVED / "element_summary" / f"{player_id}.json").read_bytes()
        ),
    )

    await run_after_hourly_sync(db_session, store)

    assert (await stats_of(db_session, 57))[MOVED_FIXTURE] == expected_stats(
        history[MOVED_FIXTURE], 1
    )


async def test_the_final_run_after_the_gameweek_is_checked_completes_the_fixtures(
    db_session: AsyncSession, store: RawStore, fpl: Fpl
) -> None:
    stop_after_gameweek_1(fpl)
    await set_data_checked(db_session, False)
    await run_after_hourly_sync(db_session, store)
    element = next(e for e in fpl.live["elements"] if e["id"] == 1)
    element["stats"]["total_points"] += 2
    await set_data_checked(db_session, True)

    await run_after_hourly_sync(db_session, store)
    await run_after_hourly_sync(db_session, store)

    (stored,) = (await stats_of(db_session, 1)).values()
    assert stored["total_points"] == element["stats"]["total_points"]
    assert all(
        f.stats_complete
        for f in (await stored_fixtures(db_session)).values()
        if f.finished and f.started
    )
    assert fpl.live_requests == [1, 1]


async def test_a_run_after_every_fixture_is_complete_changes_nothing(
    db_session: AsyncSession, store: RawStore, fpl: Fpl
) -> None:
    stop_after_gameweek_1(fpl)
    await run_after_hourly_sync(db_session, store)
    before = {p: await stats_of(db_session, p) for p in SINGLE_PLAYERS}
    count = await row_count(db_session)

    await run_after_hourly_sync(db_session, store)

    assert fpl.live_requests == [1]
    assert await row_count(db_session) == count
    assert {p: await stats_of(db_session, p) for p in SINGLE_PLAYERS} == before


async def test_a_second_run_of_an_unfinished_gameweek_gives_the_same_rows(
    db_session: AsyncSession, store: RawStore, fpl: Fpl
) -> None:
    stop_after_gameweek_1(fpl)
    fixture_in(fpl.fixtures, CLUB_3_FIXTURE)["finished"] = False
    play_moved_fixture_in_gameweek_1(fpl)
    await run_after_hourly_sync(db_session, store)
    before = {p: await stats_of(db_session, p) for p in SINGLE_PLAYERS + DOUBLE_PLAYERS}
    count = await row_count(db_session)

    await run_after_hourly_sync(db_session, store)

    after = {p: await stats_of(db_session, p) for p in SINGLE_PLAYERS + DOUBLE_PLAYERS}
    assert after == before
    assert await row_count(db_session) == count


async def test_nothing_is_fetched_before_a_fixture_starts(
    db_session: AsyncSession, store: RawStore, fpl: Fpl
) -> None:
    for item in fpl.fixtures:
        item["started"] = False
        item["finished"] = False

    await run_after_hourly_sync(db_session, store)

    assert fpl.live_requests == []
    assert await row_count(db_session) == 0


async def test_the_next_gameweek_is_stored_once_its_fixtures_start(
    db_session: AsyncSession, store: RawStore, fpl: Fpl
) -> None:
    stop_after_gameweek_1(fpl)
    await run_after_hourly_sync(db_session, store)
    for item in fpl.fixtures:
        if item["event"] == 2:
            item["started"] = True
            item["finished"] = True

    await run_after_hourly_sync(db_session, store)

    assert fpl.live_requests == [1, 2]


async def test_fixtures_are_read_from_the_stored_ones_without_a_request(
    db_session: AsyncSession, store: RawStore, fpl: Fpl
) -> None:
    stop_after_gameweek_1(fpl)
    save_fixtures(store)
    await load_fixtures(db_session, store)

    await run_post_gameweek(db_session, store)

    assert fpl.fixtures_requests == 1
    assert fpl.live_requests == [1]
    assert (await stored_fixtures(db_session))[CLUB_3_FIXTURE].stats_complete is True


async def test_a_complete_row_stored_without_the_model_stats_stays_empty(
    db_session: AsyncSession, store: RawStore, fpl: Fpl
) -> None:
    stop_after_gameweek_1(fpl)
    await run_after_hourly_sync(db_session, store)
    empty = dict.fromkeys(MODEL_STATS)
    await db_session.execute(update(PlayerFixtureStats).values(empty))

    await run_after_hourly_sync(db_session, store)

    (stored,) = (await stats_of(db_session, 1)).values()
    assert {field: stored[field] for field in MODEL_STATS} == empty


async def test_refreshing_fixtures_keeps_the_complete_flag(
    db_session: AsyncSession, store: RawStore, fpl: Fpl
) -> None:
    stop_after_gameweek_1(fpl)
    await run_after_hourly_sync(db_session, store)

    await load_fixtures(db_session, store)

    assert (await stored_fixtures(db_session))[CLUB_3_FIXTURE].stats_complete is True


async def test_a_live_response_missing_a_stat_stores_nothing(
    db_session: AsyncSession, store: RawStore, fpl: Fpl
) -> None:
    stop_after_gameweek_1(fpl)
    del fpl.live["elements"][3]["stats"]["bps"]

    with pytest.raises(FplShapeError):
        await run_after_hourly_sync(db_session, store)

    assert await row_count(db_session) == 0
    assert all(
        not f.stats_complete for f in (await stored_fixtures(db_session)).values()
    )


async def test_an_element_summary_without_the_fixture_stores_nothing(
    db_session: AsyncSession,
    store: RawStore,
    fpl: Fpl,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    stop_after_gameweek_1(fpl)
    play_moved_fixture_in_gameweek_1(fpl)
    summary = saved_element_summary(57)
    summary["history"] = [
        h for h in summary["history"] if h["fixture"] != MOVED_FIXTURE
    ]
    monkeypatch.setattr(
        post_gameweek,
        "fetch_element_summary",
        lambda player_id: (
            json.dumps(summary).encode()
            if player_id == 57
            else (SAVED / "element_summary" / f"{player_id}.json").read_bytes()
        ),
    )

    with pytest.raises(FplShapeError, match=str(MOVED_FIXTURE)):
        await run_after_hourly_sync(db_session, store)

    assert await row_count(db_session) == 0


async def test_a_player_who_is_not_stored_is_skipped_and_stored_once_they_are(
    db_session: AsyncSession,
    store: RawStore,
    fpl: Fpl,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    stop_after_gameweek_1(fpl)
    await db_session.execute(delete(Player).where(Player.id == 1))

    await run_after_hourly_sync(db_session, store)

    assert "Players not stored, skipped: [1]" in caplog.text
    assert await stats_of(db_session, 1) == {}
    assert len(await stats_of(db_session, 2)) == 1
    fixtures = await stored_fixtures(db_session)
    assert not any(fixture.stats_complete for fixture in fixtures.values())

    save_player_list(store, monkeypatch, FIXTURE.read_bytes(), LATER)
    await load_players(db_session, store)
    await run_after_hourly_sync(db_session, store)

    assert len(await stats_of(db_session, 1)) == 1
    fixtures = await stored_fixtures(db_session)
    assert fixtures[CLUB_3_FIXTURE].stats_complete is True


async def test_a_player_who_changed_club_keeps_the_fixture_they_played(
    db_session: AsyncSession, store: RawStore, fpl: Fpl
) -> None:
    stop_after_gameweek_1(fpl)
    fpl.live = live_of([CHANGED_CLUB_PLAYER])
    element = fpl.live["elements"][0]
    (explained,) = element["explain"]

    await run_after_hourly_sync(db_session, store)

    assert await stats_of(db_session, CHANGED_CLUB_PLAYER) == {
        explained["fixture"]: expected_stats(element["stats"], 1)
    }
    assert fpl.element_summary_requests == [CHANGED_CLUB_PLAYER]


async def test_a_player_who_changed_club_does_not_fail_when_their_club_has_no_fixture(
    db_session: AsyncSession, store: RawStore, fpl: Fpl
) -> None:
    stop_after_gameweek_1(fpl)
    fpl.live = live_of([CHANGED_CLUB_PLAYER])
    club_fixture = fixture_in(fpl.fixtures, CLUB_3_FIXTURE)
    club_fixture["event"] = None
    await db_session.execute(
        update(Player).where(Player.id == CHANGED_CLUB_PLAYER).values(club_id=3)
    )

    await run_after_hourly_sync(db_session, store)

    assert len(await stats_of(db_session, CHANGED_CLUB_PLAYER)) == 1


async def test_a_missing_history_row_of_an_unfinished_fixture_is_skipped(
    db_session: AsyncSession,
    store: RawStore,
    fpl: Fpl,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    stop_after_gameweek_1(fpl)
    move_fixture_into_gameweek_1(fpl, started=True, finished=False)
    summary = saved_element_summary(57)
    summary["history"] = [
        h for h in summary["history"] if h["fixture"] != MOVED_FIXTURE
    ]
    monkeypatch.setattr(
        post_gameweek,
        "fetch_element_summary",
        lambda player_id: (
            json.dumps(summary).encode()
            if player_id == 57
            else (SAVED / "element_summary" / f"{player_id}.json").read_bytes()
        ),
    )

    await run_after_hourly_sync(db_session, store)

    assert list(await stats_of(db_session, 57)) == [CLUB_3_FIXTURE]
    assert list(await stats_of(db_session, 58)) == [CLUB_3_FIXTURE, MOVED_FIXTURE]


async def sides_of(session: AsyncSession, player_id: int) -> dict[int, tuple[Any, ...]]:
    """The player's stored (club, opponent, was_home) by fixture."""
    session.expire_all()
    rows = await session.scalars(
        select(PlayerFixtureStats).where(PlayerFixtureStats.player_id == player_id)
    )
    return {
        row.fixture_id: (row.club_id, row.opponent_id, row.was_home) for row in rows
    }


async def test_a_single_fixture_row_stores_the_club_opponent_and_side(
    db_session: AsyncSession, store: RawStore, fpl: Fpl
) -> None:
    stop_after_gameweek_1(fpl)

    await run_after_hourly_sync(db_session, store)

    for player_id in SINGLE_PLAYERS:
        club_id = await db_session.scalar(
            select(Player.club_id).where(Player.id == player_id)
        )
        ((fixture_id, side),) = (await sides_of(db_session, player_id)).items()
        item = fixture_in(fpl.fixtures, fixture_id)
        was_home = item["team_h"] == club_id
        opponent = item["team_a"] if was_home else item["team_h"]
        assert side == (club_id, opponent, was_home)


async def test_a_double_gameweek_row_stores_the_side_from_the_history(
    db_session: AsyncSession, store: RawStore, fpl: Fpl
) -> None:
    stop_after_gameweek_1(fpl)
    play_moved_fixture_in_gameweek_1(fpl)

    await run_after_hourly_sync(db_session, store)

    for player_id in DOUBLE_PLAYERS:
        history = {
            row["fixture"]: row for row in saved_element_summary(player_id)["history"]
        }
        for fixture_id, side in (await sides_of(db_session, player_id)).items():
            item = fixture_in(fpl.fixtures, fixture_id)
            row = history[fixture_id]
            club_id = item["team_h"] if row["was_home"] else item["team_a"]
            assert side == (club_id, row["opponent_team"], row["was_home"])


async def test_a_player_who_changed_club_stores_the_club_they_played_for(
    db_session: AsyncSession, store: RawStore, fpl: Fpl
) -> None:
    stop_after_gameweek_1(fpl)
    fpl.live = live_of([CHANGED_CLUB_PLAYER])

    await run_after_hourly_sync(db_session, store)

    assert await sides_of(db_session, CHANGED_CLUB_PLAYER) == {
        CLUB_9_FIXTURE: (9, 8, True)
    }
