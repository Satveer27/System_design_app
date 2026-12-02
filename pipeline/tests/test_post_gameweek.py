import json

import pytest
from app.fpl.errors import FplShapeError
from app.models import Player
from botocore.client import BaseClient
from post_gameweek_helpers import (
    BUCKET,
    CHANGED_CLUB_PLAYER,
    CLUB_3_FIXTURE,
    CLUB_9_FIXTURE,
    DOUBLE_PLAYERS,
    MOVED_FIXTURE,
    SAVED,
    SINGLE_PLAYERS,
    Fpl,
    expected_stats,
    fixture_in,
    keys,
    live_of,
    move_fixture_into_gameweek_1,
    play_moved_fixture_in_gameweek_1,
    row_count,
    saved_element_summary,
    stats_of,
    stop_after_gameweek_1,
    stored_fixtures,
)
from saved_player_list import FIXTURE, LATER, save_player_list
from sqlalchemy import delete, update
from sqlalchemy.ext.asyncio import AsyncSession

from tasks import post_gameweek
from tasks.load_fixtures import load_fixtures
from tasks.load_players import load_players
from tasks.post_gameweek import run_post_gameweek
from tasks.raw_store import RawStore

pytestmark = pytest.mark.usefixtures("players_loaded")


async def test_single_fixture_players_get_the_stats_from_live(
    db_session: AsyncSession, store: RawStore, fpl: Fpl
) -> None:
    stop_after_gameweek_1(fpl)

    await run_post_gameweek(db_session, store)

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

    await run_post_gameweek(db_session, store)

    (key,) = keys(s3, "live/gw1/")
    saved = s3.get_object(Bucket=BUCKET, Key=key)["Body"].read()
    assert json.loads(saved) == fpl.live
    assert len(keys(s3, "fixtures/")) == 1


async def test_a_double_gameweek_gives_a_row_for_each_fixture(
    db_session: AsyncSession, store: RawStore, s3: BaseClient, fpl: Fpl
) -> None:
    stop_after_gameweek_1(fpl)
    play_moved_fixture_in_gameweek_1(fpl)

    await run_post_gameweek(db_session, store)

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

    await run_post_gameweek(db_session, store)

    points = {row["total_points"] for row in (await stats_of(db_session, 57)).values()}
    assert 99 not in points


async def test_only_started_fixtures_of_a_double_gameweek_are_stored(
    db_session: AsyncSession, store: RawStore, fpl: Fpl
) -> None:
    stop_after_gameweek_1(fpl)
    move_fixture_into_gameweek_1(fpl, started=False, finished=False)

    await run_post_gameweek(db_session, store)

    assert list(await stats_of(db_session, 57)) == [CLUB_3_FIXTURE]
    assert (await stored_fixtures(db_session))[MOVED_FIXTURE].stats_complete is False


async def test_a_blank_gameweek_gives_no_rows(
    db_session: AsyncSession, store: RawStore, fpl: Fpl
) -> None:
    stop_after_gameweek_1(fpl)
    fixture_in(fpl.fixtures, CLUB_3_FIXTURE)["event"] = None

    await run_post_gameweek(db_session, store)

    assert await stats_of(db_session, 57) == {}
    assert await stats_of(db_session, 58) == {}
    assert len(await stats_of(db_session, 1)) == 1


async def test_a_double_gameweek_in_the_stored_fixtures_is_found_before_it_is_played(
    db_session: AsyncSession, store: RawStore, fpl: Fpl
) -> None:
    stop_after_gameweek_1(fpl)
    move_fixture_into_gameweek_1(fpl, started=False, finished=False)

    await run_post_gameweek(db_session, store)

    assert sorted(fpl.element_summary_requests) == sorted(DOUBLE_PLAYERS)


async def test_started_fixtures_are_stored_and_not_flagged_until_finished(
    db_session: AsyncSession, store: RawStore, fpl: Fpl
) -> None:
    stop_after_gameweek_1(fpl)
    for item in fpl.fixtures:
        if item["id"] == CLUB_9_FIXTURE:
            item["finished"] = False

    await run_post_gameweek(db_session, store)

    fixtures = await stored_fixtures(db_session)
    assert fixtures[CLUB_9_FIXTURE].stats_complete is False
    assert fixtures[CLUB_3_FIXTURE].stats_complete is True
    assert len(await stats_of(db_session, 209)) == 1


async def test_a_later_run_replaces_the_stats_of_an_unfinished_fixture(
    db_session: AsyncSession, store: RawStore, fpl: Fpl
) -> None:
    stop_after_gameweek_1(fpl)
    fixture_in(fpl.fixtures, CLUB_9_FIXTURE)["finished"] = False
    await run_post_gameweek(db_session, store)
    element = next(e for e in fpl.live["elements"] if e["id"] == 209)
    element["stats"]["total_points"] += 3
    fixture_in(fpl.fixtures, CLUB_9_FIXTURE)["finished"] = True

    await run_post_gameweek(db_session, store)

    fixture_id = element["explain"][0]["fixture"]
    assert (await stats_of(db_session, 209))[fixture_id]["total_points"] == element[
        "stats"
    ]["total_points"]
    assert (await stored_fixtures(db_session))[CLUB_9_FIXTURE].stats_complete is True


async def test_a_run_after_every_fixture_is_complete_changes_nothing(
    db_session: AsyncSession, store: RawStore, fpl: Fpl
) -> None:
    stop_after_gameweek_1(fpl)
    await run_post_gameweek(db_session, store)
    before = {p: await stats_of(db_session, p) for p in SINGLE_PLAYERS}
    count = await row_count(db_session)

    await run_post_gameweek(db_session, store)

    assert fpl.live_requests == [1]
    assert await row_count(db_session) == count
    assert {p: await stats_of(db_session, p) for p in SINGLE_PLAYERS} == before


async def test_a_second_run_of_an_unfinished_gameweek_gives_the_same_rows(
    db_session: AsyncSession, store: RawStore, fpl: Fpl
) -> None:
    stop_after_gameweek_1(fpl)
    fixture_in(fpl.fixtures, CLUB_3_FIXTURE)["finished"] = False
    play_moved_fixture_in_gameweek_1(fpl)
    await run_post_gameweek(db_session, store)
    before = {p: await stats_of(db_session, p) for p in SINGLE_PLAYERS + DOUBLE_PLAYERS}
    count = await row_count(db_session)

    await run_post_gameweek(db_session, store)

    after = {p: await stats_of(db_session, p) for p in SINGLE_PLAYERS + DOUBLE_PLAYERS}
    assert after == before
    assert await row_count(db_session) == count


async def test_nothing_is_fetched_before_a_fixture_starts(
    db_session: AsyncSession, store: RawStore, fpl: Fpl
) -> None:
    for item in fpl.fixtures:
        item["started"] = False
        item["finished"] = False

    await run_post_gameweek(db_session, store)

    assert fpl.live_requests == []
    assert await row_count(db_session) == 0


async def test_the_next_gameweek_is_stored_once_its_fixtures_start(
    db_session: AsyncSession, store: RawStore, fpl: Fpl
) -> None:
    stop_after_gameweek_1(fpl)
    await run_post_gameweek(db_session, store)
    for item in fpl.fixtures:
        if item["event"] == 2:
            item["started"] = True
            item["finished"] = True

    await run_post_gameweek(db_session, store)

    assert fpl.live_requests == [1, 2]


async def test_fixtures_are_refreshed_with_scores_and_status(
    db_session: AsyncSession,
    store: RawStore,
    fpl: Fpl,
) -> None:
    stop_after_gameweek_1(fpl)
    await run_post_gameweek(db_session, store)
    live_fixture = fixture_in(fpl.fixtures, CLUB_9_FIXTURE)
    live_fixture["team_h_score"] = 7
    live_fixture["team_a_score"] = 6

    await run_post_gameweek(db_session, store)

    stored = (await stored_fixtures(db_session))[CLUB_9_FIXTURE]
    assert (stored.home_score, stored.away_score) == (7, 6)
    assert stored.started is True
    assert stored.finished is True


async def test_refreshing_fixtures_keeps_the_complete_flag(
    db_session: AsyncSession, store: RawStore, fpl: Fpl
) -> None:
    stop_after_gameweek_1(fpl)
    await run_post_gameweek(db_session, store)

    await load_fixtures(db_session, store)

    assert (await stored_fixtures(db_session))[CLUB_3_FIXTURE].stats_complete is True


async def test_a_live_response_missing_a_stat_stores_nothing(
    db_session: AsyncSession, store: RawStore, fpl: Fpl
) -> None:
    stop_after_gameweek_1(fpl)
    del fpl.live["elements"][3]["stats"]["bps"]

    with pytest.raises(FplShapeError):
        await run_post_gameweek(db_session, store)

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
        await run_post_gameweek(db_session, store)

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

    await run_post_gameweek(db_session, store)

    assert "Players not stored, skipped: [1]" in caplog.text
    assert await stats_of(db_session, 1) == {}
    assert len(await stats_of(db_session, 2)) == 1
    fixtures = await stored_fixtures(db_session)
    assert not any(fixture.stats_complete for fixture in fixtures.values())

    save_player_list(store, monkeypatch, FIXTURE.read_bytes(), LATER)
    await load_players(db_session, store)
    await run_post_gameweek(db_session, store)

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

    await run_post_gameweek(db_session, store)

    assert await stats_of(db_session, CHANGED_CLUB_PLAYER) == {
        explained["fixture"]: expected_stats(element["stats"], 1)
    }
    assert fpl.element_summary_requests == []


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

    await run_post_gameweek(db_session, store)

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

    await run_post_gameweek(db_session, store)

    assert list(await stats_of(db_session, 57)) == [CLUB_3_FIXTURE]
    assert list(await stats_of(db_session, 58)) == [CLUB_3_FIXTURE, MOVED_FIXTURE]
