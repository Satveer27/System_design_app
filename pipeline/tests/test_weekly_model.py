import json
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from io import BytesIO
from typing import Any

import joblib
import numpy as np
import pandas as pd
import pytest
from app.config import S3Settings
from app.fpl.bootstrap import Position
from app.models import (
    ExpectedPointsSnapshot,
    Fixture,
    Gameweek,
    ModelVersion,
    PlayerFixtureStats,
    Prediction,
    TrainingRun,
)
from botocore.client import BaseClient
from conftest import BUCKET
from ml_data import full_history
from saved_player_list import FIXTURE, save_player_list
from sqlalchemy import delete, func, select, update
from sqlalchemy.ext.asyncio import AsyncSession
from test_post_gameweek import (
    DOUBLE_PLAYERS,
    MOVED_FIXTURE,
    Fpl,
    live_of,
    play_moved_fixture_in_gameweek_1,
    run_after_hourly_sync,
    saved_fixtures,
    saved_live,
    stop_after_gameweek_1,
)

from ml import model
from ml.history import HISTORY_COLUMNS
from ml.history_store import HistoryStore, HistoryStoreError
from ml.model_store import ModelStore
from ml.versions import ACTIVE, VERSIONS
from tasks.load_clubs_gameweeks import load_clubs_gameweeks
from tasks.load_players import load_players
from tasks.raw_store import RawStore
from tasks.weekly_model import (
    Decision,
    check_gameweek,
    gameweek_rows,
    goes_on,
    save_history,
    train,
)

SEASON = "2026-27"
NOW = datetime(2026, 8, 25, 9, 0, tzinfo=UTC)
FAR_DEADLINE = NOW + timedelta(days=3)
DOUBLE_CLUBS = [3, 9]
# Real player 1 played fixture 1 at home for club 1 in gameweek 1.
PLAYER = 1
NOT_STORED = ["own_goals", "penalties_saved", "penalties_missed"]
STORED_STATS = [
    "minutes",
    "starts",
    "goals_scored",
    "assists",
    "clean_sheets",
    "goals_conceded",
    "yellow_cards",
    "red_cards",
    "saves",
    "bonus",
    "bps",
    "defensive_contribution",
    "expected_goals",
    "expected_assists",
    "threat",
    "creativity",
    "influence",
    "total_points",
]
TRAINED_GAMEWEEKS = 3
Row = dict[str, Any]


def saved_players() -> dict[int, Row]:
    players: list[Row] = json.loads(FIXTURE.read_bytes())["elements"]
    return {player["id"]: player for player in players}


def players_still_at_their_club() -> list[int]:
    """Players of the saved gameweek 1 whose club now is the one they played for."""
    players = saved_players()
    fixtures = {item["id"]: item for item in saved_fixtures()}
    still = []
    for element in saved_live()["elements"]:
        if element["id"] not in players or len(element["explain"]) != 1:
            continue
        fixture = fixtures[element["explain"][0]["fixture"]]
        if players[element["id"]]["team"] in (fixture["team_h"], fixture["team_a"]):
            still.append(element["id"])
    return still


@pytest.fixture(scope="module")
def history() -> pd.DataFrame:
    return full_history()


@pytest.fixture
def history_store(s3: BaseClient) -> HistoryStore:
    return HistoryStore(S3Settings())


@pytest.fixture
def model_store(s3: BaseClient) -> ModelStore:
    return ModelStore(S3Settings())


@pytest.fixture
def fpl(monkeypatch: pytest.MonkeyPatch) -> Fpl:
    """FPL after gameweek 1, with the players still at the club they played for."""
    fpl = Fpl(monkeypatch)
    stop_after_gameweek_1(fpl)
    fpl.live = live_of(players_still_at_their_club())
    return fpl


@pytest.fixture(autouse=True)
async def players_loaded(
    db_session: AsyncSession, store: RawStore, monkeypatch: pytest.MonkeyPatch
) -> None:
    save_player_list(store, monkeypatch, FIXTURE.read_bytes())
    await load_clubs_gameweeks(db_session, store)
    await load_players(db_session, store)
    await db_session.execute(delete(Prediction))


async def make_current(
    session: AsyncSession, gameweek: int, deadline: datetime = FAR_DEADLINE
) -> None:
    """The gameweek is the current one and the one after it is next."""
    await session.execute(
        update(Gameweek).values(
            is_current=Gameweek.id == gameweek, is_next=Gameweek.id == gameweek + 1
        )
    )
    await set_next_deadline(session, deadline)


async def set_next_deadline(session: AsyncSession, deadline: datetime) -> None:
    await session.execute(
        update(Gameweek).where(Gameweek.is_next).values(deadline_time=deadline)
    )


async def play_gameweek_1(session: AsyncSession, store: RawStore) -> None:
    """Stores gameweek 1's fixtures and stats as the hourly jobs do. Gameweek 1 is
    current and gameweek 2 is next, with its deadline days away."""
    await run_after_hourly_sync(session, store)
    await make_current(session, 1)


@pytest.fixture
async def gameweek_1_played(
    db_session: AsyncSession, store: RawStore, fpl: Fpl
) -> None:
    await play_gameweek_1(db_session, store)


async def update_fixture(session: AsyncSession, fixture_id: int, **values: Any) -> None:
    await session.execute(
        update(Fixture).where(Fixture.id == fixture_id).values(**values)
    )


async def add_training_run(session: AsyncSession) -> TrainingRun:
    version = await session.scalar(
        select(ModelVersion).where(ModelVersion.name == "v0")
    )
    if version is None:
        version = ModelVersion(
            name="v0", summary="Test", released_on=date(2026, 8, 1), results={}
        )
        session.add(version)
        await session.flush()
    run = TrainingRun(
        model_version_id=version.id,
        season=SEASON,
        last_gameweek=1,
        row_count=1,
        model_s3_key="ml/models/v0/2026-27/gw1.joblib",
        trained_at=NOW,
    )
    session.add(run)
    await session.flush()
    return run


async def add_prediction(
    session: AsyncSession, season: str, gameweek: int, ruled_out: bool = False
) -> None:
    """Stores a prediction of the real player for the gameweek."""
    run = await add_training_run(session)
    player = saved_players()[PLAYER]
    zero = Decimal(0)
    session.add(
        Prediction(
            season=season,
            gameweek=gameweek,
            code=player["code"],
            player_id=PLAYER,
            club_id=player["team"],
            position=Position(player["element_type"]),
            price=Decimal("5.0"),
            training_run_id=run.id,
            expected_points=zero,
            playing_points=zero,
            goals_points=zero,
            assists_points=zero,
            clean_sheet_points=zero,
            saves_points=zero,
            goals_conceded_points=zero,
            bonus_points=zero,
            defensive_contribution_points=zero,
            cards_points=zero,
            expected_goals=zero,
            expected_assists=zero,
            expected_saves=zero,
            clean_sheet_chance=zero,
            expected_to_play=not ruled_out,
            ruled_out=ruled_out,
            predicted_at=NOW,
        )
    )
    await session.flush()


def saved_keys(s3: BaseClient) -> list[str]:
    listing = s3.list_objects_v2(Bucket=BUCKET)
    return [item["Key"] for item in listing.get("Contents", [])]


def model_keys(s3: BaseClient) -> list[str]:
    return [key for key in saved_keys(s3) if key.startswith("ml/models/")]


def history_keys(s3: BaseClient) -> list[str]:
    return [key for key in saved_keys(s3) if key.startswith("ml/history/")]


def saved_gameweek(s3: BaseClient, gameweek: int) -> pd.DataFrame:
    key = f"ml/history/{SEASON}/gw{gameweek}.parquet"
    body = s3.get_object(Bucket=BUCKET, Key=key)["Body"].read()
    return pd.read_parquet(BytesIO(body))


def row_of(rows: pd.DataFrame, player_id: int) -> Row:
    (row,) = rows[rows["id"] == player_id].to_dict("records")
    return dict(row)


# check_gameweek


@pytest.mark.usefixtures("gameweek_1_played")
async def test_trains_once_every_fixture_is_finished_with_stats(
    db_session: AsyncSession,
) -> None:
    assert await check_gameweek(db_session, NOW) is Decision.TRAIN


@pytest.mark.usefixtures("gameweek_1_played")
async def test_stops_when_the_next_gameweek_is_already_predicted(
    db_session: AsyncSession,
) -> None:
    await add_prediction(db_session, SEASON, 2)

    assert await check_gameweek(db_session, NOW) is Decision.STOP


@pytest.mark.usefixtures("gameweek_1_played")
async def test_predictions_of_another_gameweek_or_season_do_not_stop_it(
    db_session: AsyncSession,
) -> None:
    await add_prediction(db_session, SEASON, 1)
    await add_prediction(db_session, "2025-26", 2)

    assert await check_gameweek(db_session, NOW) is Decision.TRAIN


@pytest.mark.usefixtures("gameweek_1_played")
async def test_a_predicted_next_gameweek_stops_it_even_near_the_deadline(
    db_session: AsyncSession,
) -> None:
    await add_prediction(db_session, SEASON, 2)
    await set_next_deadline(db_session, NOW + timedelta(hours=1))

    assert await check_gameweek(db_session, NOW) is Decision.STOP


@pytest.mark.usefixtures("gameweek_1_played")
async def test_waits_for_an_unfinished_fixture(db_session: AsyncSession) -> None:
    await update_fixture(db_session, 10, finished=False)

    assert await check_gameweek(db_session, NOW) is Decision.STOP


@pytest.mark.usefixtures("gameweek_1_played")
async def test_waits_for_a_fixture_that_has_not_started(
    db_session: AsyncSession,
) -> None:
    await update_fixture(db_session, 10, started=None, finished=None)

    assert await check_gameweek(db_session, NOW) is Decision.STOP


@pytest.mark.usefixtures("gameweek_1_played")
async def test_waits_for_the_stats_of_a_finished_fixture(
    db_session: AsyncSession,
) -> None:
    await db_session.execute(
        delete(PlayerFixtureStats).where(PlayerFixtureStats.fixture_id == 10)
    )

    assert await check_gameweek(db_session, NOW) is Decision.STOP


@pytest.mark.usefixtures("gameweek_1_played")
async def test_waits_while_a_finished_fixture_has_the_stats_stored_in_play(
    db_session: AsyncSession, store: RawStore
) -> None:
    """The fixture's rows were stored during play, before bonus points were given,
    and the fixture load has since marked it finished."""
    final = PlayerFixtureStats.fixture_id == 10
    bonus = dict(
        (
            await db_session.execute(
                select(PlayerFixtureStats.player_id, PlayerFixtureStats.bonus).where(
                    final
                )
            )
        ).all()
    )
    assert sum(bonus.values()) > 0
    await db_session.execute(
        update(PlayerFixtureStats)
        .where(final)
        .values(bonus=0, minutes=PlayerFixtureStats.minutes / 2)
    )

    assert await check_gameweek(db_session, NOW) is Decision.STOP

    await db_session.execute(update(Fixture).values(stats_complete=False))
    await run_after_hourly_sync(db_session, store)
    await make_current(db_session, 1)

    assert await check_gameweek(db_session, NOW) is Decision.TRAIN


def test_every_finished_fixture_of_the_history_has_bonus_points(
    history: pd.DataFrame,
) -> None:
    bonus = history.groupby(["season", "gameweek", "fixture"])["bonus"].sum()

    assert (bonus > 0).all()


@pytest.mark.usefixtures("gameweek_1_played")
async def test_does_not_wait_for_fpl_to_check_the_data(
    db_session: AsyncSession,
) -> None:
    await db_session.execute(update(Gameweek).values(data_checked=False))
    await db_session.execute(update(Fixture).values(stats_complete=False))

    assert await check_gameweek(db_session, NOW) is Decision.TRAIN


@pytest.mark.usefixtures("gameweek_1_played")
@pytest.mark.parametrize("new_gameweek", [2, None])
async def test_a_fixture_moved_to_another_gameweek_is_not_waited_for(
    db_session: AsyncSession, new_gameweek: int | None
) -> None:
    await update_fixture(db_session, 10, finished=False)
    assert await check_gameweek(db_session, NOW) is Decision.STOP

    await update_fixture(db_session, 10, gameweek_id=new_gameweek)

    assert await check_gameweek(db_session, NOW) is Decision.TRAIN


@pytest.mark.usefixtures("gameweek_1_played")
async def test_an_unfinished_fixture_moved_into_the_gameweek_is_waited_for(
    db_session: AsyncSession,
) -> None:
    await update_fixture(db_session, MOVED_FIXTURE, gameweek_id=1)

    assert await check_gameweek(db_session, NOW) is Decision.STOP


@pytest.mark.usefixtures("gameweek_1_played")
async def test_a_gameweek_without_fixtures_has_not_ended(
    db_session: AsyncSession,
) -> None:
    await db_session.execute(update(Fixture).values(gameweek_id=None))

    assert await check_gameweek(db_session, NOW) is Decision.STOP


@pytest.mark.usefixtures("gameweek_1_played")
@pytest.mark.parametrize(
    ("time_left", "decision"),
    [
        (timedelta(hours=5, minutes=59), Decision.PREDICT_ONLY),
        (timedelta(minutes=1), Decision.PREDICT_ONLY),
        (timedelta(hours=6), Decision.STOP),
        (timedelta(hours=7), Decision.STOP),
        (timedelta(0), Decision.STOP),
        (timedelta(hours=-1), Decision.STOP),
    ],
)
async def test_predicts_without_training_under_six_hours_before_the_deadline(
    db_session: AsyncSession, time_left: timedelta, decision: Decision
) -> None:
    await update_fixture(db_session, 10, finished=False)
    await set_next_deadline(db_session, NOW + time_left)

    assert await check_gameweek(db_session, NOW) is decision


@pytest.mark.usefixtures("gameweek_1_played")
async def test_a_finished_gameweek_trains_even_near_the_deadline(
    db_session: AsyncSession,
) -> None:
    await set_next_deadline(db_session, NOW + timedelta(hours=1))

    assert await check_gameweek(db_session, NOW) is Decision.TRAIN


@pytest.mark.usefixtures("gameweek_1_played")
async def test_a_moved_deadline_is_followed(db_session: AsyncSession) -> None:
    await update_fixture(db_session, 10, finished=False)
    await set_next_deadline(db_session, NOW + timedelta(hours=5))
    assert await check_gameweek(db_session, NOW) is Decision.PREDICT_ONLY

    await set_next_deadline(db_session, NOW + timedelta(days=1))
    assert await check_gameweek(db_session, NOW) is Decision.STOP

    await set_next_deadline(db_session, NOW + timedelta(hours=2))
    assert await check_gameweek(db_session, NOW) is Decision.PREDICT_ONLY


@pytest.mark.usefixtures("gameweek_1_played")
async def test_stops_when_there_is_no_next_gameweek(db_session: AsyncSession) -> None:
    await db_session.execute(update(Gameweek).values(is_next=False))

    assert await check_gameweek(db_session, NOW) is Decision.STOP


@pytest.mark.usefixtures("gameweek_1_played")
@pytest.mark.parametrize(
    ("time_left", "decision"),
    [(timedelta(hours=5), Decision.PREDICT_ONLY), (timedelta(days=2), Decision.STOP)],
)
async def test_before_the_first_gameweek_only_the_deadline_counts(
    db_session: AsyncSession, time_left: timedelta, decision: Decision
) -> None:
    await db_session.execute(
        update(Gameweek).values(is_current=False, is_next=Gameweek.id == 1)
    )
    await set_next_deadline(db_session, NOW + time_left)

    assert await check_gameweek(db_session, NOW) is decision


@pytest.mark.usefixtures("gameweek_1_played")
@pytest.mark.parametrize(
    ("finished", "time_left", "expected"),
    [
        (True, timedelta(days=3), True),
        (False, timedelta(hours=5), True),
        (False, timedelta(days=3), False),
    ],
)
async def test_the_later_tasks_run_unless_the_decision_is_to_stop(
    db_session: AsyncSession, finished: bool, time_left: timedelta, expected: bool
) -> None:
    await update_fixture(db_session, 10, finished=finished)
    await set_next_deadline(db_session, NOW + time_left)

    assert await goes_on(db_session, NOW) is expected


# save_history


@pytest.mark.usefixtures("gameweek_1_played")
async def test_the_ended_gameweek_is_saved_in_the_history_format(
    db_session: AsyncSession,
    history_store: HistoryStore,
    s3: BaseClient,
    history: pd.DataFrame,
) -> None:
    await save_history(db_session, history_store, NOW)

    assert history_keys(s3) == ["ml/history/2026-27/gw1.parquet"]
    saved = saved_gameweek(s3, 1)
    assert list(saved.columns) == HISTORY_COLUMNS
    assert saved.dtypes.to_dict() == history.dtypes.to_dict()
    stored = await db_session.scalar(select(func.count(PlayerFixtureStats.player_id)))
    assert len(saved) == stored
    assert not saved.duplicated(["fixture", "id"]).any()
    assert set(saved["fixture"]) == set(range(1, 11))


@pytest.mark.usefixtures("gameweek_1_played")
async def test_a_saved_row_has_the_player_the_fixture_and_its_difficulty(
    db_session: AsyncSession, history_store: HistoryStore, s3: BaseClient
) -> None:
    await save_history(db_session, history_store, NOW)

    player = saved_players()[PLAYER]
    fixture = next(item for item in saved_fixtures() if item["id"] == 1)
    assert fixture["team_h"] == player["team"]
    row = row_of(saved_gameweek(s3, 1), PLAYER)
    details = {column: row[column] for column in HISTORY_COLUMNS[:17]}
    assert details == {
        "season": SEASON,
        "gameweek": 1,
        "fixture": 1,
        "id": PLAYER,
        "code": player["code"],
        "name": f"{player['first_name']} {player['second_name']}",
        "position": "GK",
        "club": "Arsenal",
        "was_home": True,
        "kickoff_time": pd.Timestamp(fixture["kickoff_time"]),
        "price": player["now_cost"] / 10,
        "team_h_score": fixture["team_h_score"],
        "team_a_score": fixture["team_a_score"],
        "team_h_difficulty": fixture["team_h_difficulty"],
        "team_a_difficulty": fixture["team_a_difficulty"],
        "fpl_difficulty": fixture["team_h_difficulty"],
        "ruled_out": False,
    }
    assert player["element_type"] == Position.GOALKEEPER
    assert fixture["team_h_difficulty"] != fixture["team_a_difficulty"]


@pytest.mark.usefixtures("gameweek_1_played")
async def test_an_away_player_gets_the_away_sides_difficulty(
    db_session: AsyncSession, history_store: HistoryStore, s3: BaseClient
) -> None:
    await save_history(db_session, history_store, NOW)

    saved = saved_gameweek(s3, 1)
    away = saved[~saved["was_home"]]
    assert not away.empty
    assert (away["fpl_difficulty"] == away["team_a_difficulty"]).all()
    home = saved[saved["was_home"]]
    assert (home["fpl_difficulty"] == home["team_h_difficulty"]).all()


@pytest.mark.usefixtures("gameweek_1_played")
async def test_every_row_has_the_stats_fpl_gave(
    db_session: AsyncSession, history_store: HistoryStore, s3: BaseClient, fpl: Fpl
) -> None:
    await save_history(db_session, history_store, NOW)

    saved = saved_gameweek(s3, 1).set_index("id")
    assert len(fpl.live["elements"]) == len(saved)
    for element in fpl.live["elements"]:
        row = saved.loc[element["id"]]
        expected = {stat: float(element["stats"][stat]) for stat in STORED_STATS}
        assert row[STORED_STATS].to_dict() == expected


@pytest.mark.usefixtures("gameweek_1_played")
async def test_stats_the_database_does_not_hold_are_missing(
    db_session: AsyncSession, history_store: HistoryStore, s3: BaseClient
) -> None:
    await save_history(db_session, history_store, NOW)

    saved = saved_gameweek(s3, 1)
    assert saved[NOT_STORED].isna().all().all()
    assert set(HISTORY_COLUMNS[17:]) == {*STORED_STATS, *NOT_STORED}


@pytest.mark.usefixtures("gameweek_1_played")
async def test_stats_stored_before_the_model_columns_are_saved_as_missing(
    db_session: AsyncSession, history_store: HistoryStore, s3: BaseClient
) -> None:
    await db_session.execute(
        update(PlayerFixtureStats)
        .where(PlayerFixtureStats.player_id == PLAYER)
        .values(starts=None, threat=None, yellow_cards=None)
    )

    await save_history(db_session, history_store, NOW)

    row = row_of(saved_gameweek(s3, 1), PLAYER)
    assert np.isnan([row["starts"], row["threat"], row["yellow_cards"]]).all()


@pytest.mark.usefixtures("gameweek_1_played")
async def test_the_price_is_the_one_saved_before_the_deadline(
    db_session: AsyncSession, history_store: HistoryStore, s3: BaseClient
) -> None:
    player = saved_players()[PLAYER]
    db_session.add(
        ExpectedPointsSnapshot(
            gameweek_id=1,
            player_id=PLAYER,
            expected_points=None,
            price=Decimal("4.4"),
            saved_at=NOW,
            club_id=player["team"],
            position=Position.GOALKEEPER,
        )
    )
    await db_session.flush()

    await save_history(db_session, history_store, NOW)

    assert row_of(saved_gameweek(s3, 1), PLAYER)["price"] == 4.4
    assert player["now_cost"] != 44


@pytest.mark.usefixtures("gameweek_1_played")
async def test_a_player_marked_ruled_out_in_his_prediction_is_ruled_out(
    db_session: AsyncSession, history_store: HistoryStore, s3: BaseClient
) -> None:
    await add_prediction(db_session, SEASON, 1, ruled_out=True)

    await save_history(db_session, history_store, NOW)

    saved = saved_gameweek(s3, 1)
    assert saved.loc[saved["ruled_out"], "id"].tolist() == [PLAYER]


@pytest.mark.usefixtures("gameweek_1_played")
async def test_a_club_has_the_name_the_earlier_history_uses(
    db_session: AsyncSession,
    history_store: HistoryStore,
    s3: BaseClient,
    history: pd.DataFrame,
) -> None:
    await save_history(db_session, history_store, NOW)

    this_season = history[history["season"] == SEASON]
    assert set(saved_gameweek(s3, 1)["club"]) == set(this_season["club"])


async def split_gameweek_1_in_two(session: AsyncSession) -> None:
    """Real fixtures 6 to 10 now belong to gameweek 2, the current one, and the
    fixtures it had are postponed."""
    await session.execute(
        update(Fixture).where(Fixture.gameweek_id == 2).values(gameweek_id=None)
    )
    await session.execute(
        update(Fixture).where(Fixture.id.between(6, 10)).values(gameweek_id=2)
    )
    await make_current(session, 2)


@pytest.mark.usefixtures("gameweek_1_played")
async def test_the_last_two_gameweeks_are_saved(
    db_session: AsyncSession, history_store: HistoryStore, s3: BaseClient
) -> None:
    await split_gameweek_1_in_two(db_session)

    await save_history(db_session, history_store, NOW)

    assert history_keys(s3) == [
        "ml/history/2026-27/gw1.parquet",
        "ml/history/2026-27/gw2.parquet",
    ]
    for gameweek, fixtures in [(1, range(1, 6)), (2, range(6, 11))]:
        saved = saved_gameweek(s3, gameweek)
        assert set(saved["fixture"]) == set(fixtures)
        assert (saved["gameweek"] == gameweek).all()


@pytest.mark.usefixtures("gameweek_1_played")
async def test_only_the_last_two_gameweeks_are_saved(
    db_session: AsyncSession, history_store: HistoryStore, s3: BaseClient
) -> None:
    await split_gameweek_1_in_two(db_session)
    await db_session.execute(
        update(Fixture).where(Fixture.gameweek_id.in_([2, 3])).values(gameweek_id=None)
    )
    await db_session.execute(
        update(Fixture).where(Fixture.id.between(6, 10)).values(gameweek_id=3)
    )
    await make_current(db_session, 3)

    await save_history(db_session, history_store, NOW)

    assert history_keys(s3) == ["ml/history/2026-27/gw3.parquet"]


@pytest.mark.usefixtures("gameweek_1_played")
async def test_a_correction_by_fpl_to_the_gameweek_before_is_saved(
    db_session: AsyncSession, history_store: HistoryStore, s3: BaseClient
) -> None:
    await split_gameweek_1_in_two(db_session)
    await save_history(db_session, history_store, NOW)
    before = row_of(saved_gameweek(s3, 1), PLAYER)
    await db_session.execute(
        update(PlayerFixtureStats)
        .where(PlayerFixtureStats.player_id == PLAYER)
        .values(bonus=3, total_points=before["total_points"] + 3)
    )

    await save_history(db_session, history_store, NOW)

    after = row_of(saved_gameweek(s3, 1), PLAYER)
    assert after["bonus"] == 3
    assert after["total_points"] == before["total_points"] + 3
    assert len(history_keys(s3)) == 2


@pytest.mark.usefixtures("gameweek_1_played")
async def test_saving_twice_gives_the_same_file(
    db_session: AsyncSession, history_store: HistoryStore, s3: BaseClient
) -> None:
    await save_history(db_session, history_store, NOW)
    first = saved_gameweek(s3, 1)

    await save_history(db_session, history_store, NOW)

    pd.testing.assert_frame_equal(saved_gameweek(s3, 1), first)
    assert len(history_keys(s3)) == 1


@pytest.mark.usefixtures("gameweek_1_played")
async def test_saving_writes_only_under_the_history(
    db_session: AsyncSession, history_store: HistoryStore, s3: BaseClient
) -> None:
    before = set(saved_keys(s3))

    await save_history(db_session, history_store, NOW)

    assert set(saved_keys(s3)) - before == {"ml/history/2026-27/gw1.parquet"}


async def test_a_double_gameweek_has_a_row_for_each_fixture(
    db_session: AsyncSession, store: RawStore, fpl: Fpl
) -> None:
    players = saved_players()
    single = [
        player
        for player in players_still_at_their_club()
        if players[player]["team"] not in DOUBLE_CLUBS
    ]
    fpl.live = live_of(single + DOUBLE_PLAYERS)
    play_moved_fixture_in_gameweek_1(fpl)
    await play_gameweek_1(db_session, store)

    saved = await gameweek_rows(db_session, 1)

    assert list(saved.columns) == HISTORY_COLUMNS
    assert MOVED_FIXTURE in set(saved["fixture"])
    for player in DOUBLE_PLAYERS:
        rows = saved[saved["id"] == player]
        assert len(rows) == 2
        assert rows["fixture"].nunique() == 2
    assert (saved.loc[saved["id"].isin(single), "id"].value_counts() == 1).all()


@pytest.mark.usefixtures("gameweek_1_played")
@pytest.mark.parametrize("time_left", [timedelta(hours=5), timedelta(days=2)])
async def test_nothing_is_saved_while_a_fixture_is_unfinished(
    db_session: AsyncSession,
    history_store: HistoryStore,
    s3: BaseClient,
    time_left: timedelta,
) -> None:
    await update_fixture(db_session, 10, finished=False)
    await set_next_deadline(db_session, NOW + time_left)

    await save_history(db_session, history_store, NOW)

    assert history_keys(s3) == []


@pytest.mark.usefixtures("gameweek_1_played")
async def test_saved_gameweeks_are_read_with_the_earlier_history(
    db_session: AsyncSession, history_store: HistoryStore, history: pd.DataFrame
) -> None:
    last_season = history[history["season"] == "2025-26"]
    history_store.write_season("2025-26", last_season)

    await save_history(db_session, history_store, NOW)

    everything = history_store.read_all()
    assert everything.dtypes.to_dict() == history.dtypes.to_dict()
    assert everything["season"].unique().tolist() == ["2025-26", SEASON]


# train


@pytest.fixture
def saved_history(history: pd.DataFrame, history_store: HistoryStore) -> pd.DataFrame:
    """The real rows of the season's first gameweeks, saved to the history."""
    rows = history[
        (history["season"] == SEASON) & (history["gameweek"] <= TRAINED_GAMEWEEKS)
    ]
    for gameweek, one_gameweek in rows.groupby("gameweek"):
        history_store.write_gameweek(SEASON, int(gameweek), one_gameweek)
    return rows


async def training_runs(session: AsyncSession) -> list[TrainingRun]:
    session.expire_all()
    runs = await session.scalars(
        select(TrainingRun)
        .join(ModelVersion, ModelVersion.id == TrainingRun.model_version_id)
        .where(ModelVersion.name == ACTIVE)
        .order_by(TrainingRun.last_gameweek)
    )
    return list(runs)


def saved_model(s3: BaseClient, key: str) -> model.Model:
    body = s3.get_object(Bucket=BUCKET, Key=key)["Body"].read()
    fitted: model.Model = joblib.load(BytesIO(body))
    return fitted


@pytest.mark.usefixtures("gameweek_1_played")
async def test_training_stores_a_run_of_the_active_model_version(
    db_session: AsyncSession,
    history_store: HistoryStore,
    model_store: ModelStore,
    saved_history: pd.DataFrame,
) -> None:
    await db_session.execute(delete(TrainingRun))
    await db_session.execute(delete(ModelVersion))

    await train(db_session, history_store, model_store, NOW)

    (run,) = await training_runs(db_session)
    assert run.season == SEASON
    assert run.last_gameweek == TRAINED_GAMEWEEKS
    assert run.row_count == len(saved_history)
    assert run.model_s3_key == f"ml/models/{ACTIVE}/2026-27/gw3.joblib"
    assert run.mlflow_run_id is None
    assert run.trained_at == NOW
    (version,) = await db_session.scalars(select(ModelVersion))
    assert version.id == run.model_version_id
    assert version.name == ACTIVE
    assert version.summary == VERSIONS[ACTIVE].summary
    assert version.released_on == VERSIONS[ACTIVE].released_on
    assert version.results == {}


@pytest.mark.usefixtures("gameweek_1_played")
async def test_the_saved_model_is_the_one_trained_on_all_the_history(
    db_session: AsyncSession,
    history_store: HistoryStore,
    model_store: ModelStore,
    s3: BaseClient,
    saved_history: pd.DataFrame,
) -> None:
    before = set(saved_keys(s3))

    await train(db_session, history_store, model_store, NOW)

    assert set(saved_keys(s3)) - before == {f"ml/models/{ACTIVE}/2026-27/gw3.joblib"}
    saved = saved_model(s3, f"ml/models/{ACTIVE}/2026-27/gw3.joblib")
    expected = model.train(history_store.read_all())
    assert saved.stats.keys() == expected.stats.keys()
    for stat, fitted in expected.stats.items():
        regression = saved.stats[stat].regression
        assert regression is not None
        assert fitted.regression is not None
        np.testing.assert_array_equal(regression[-1].coef_, fitted.regression[-1].coef_)
    np.testing.assert_array_equal(
        saved.club.regression[-1].coef_, expected.club.regression[-1].coef_
    )


@pytest.mark.usefixtures("gameweek_1_played", "saved_history")
async def test_training_twice_for_a_gameweek_leaves_one_run(
    db_session: AsyncSession,
    history_store: HistoryStore,
    model_store: ModelStore,
    s3: BaseClient,
) -> None:
    await train(db_session, history_store, model_store, NOW)
    (first,) = await training_runs(db_session)
    first_id = first.id
    later = NOW + timedelta(hours=1)

    await train(db_session, history_store, model_store, later)

    (run,) = await training_runs(db_session)
    assert run.id == first_id
    assert run.trained_at == later
    assert model_keys(s3) == [f"ml/models/{ACTIVE}/2026-27/gw3.joblib"]
    versions = await db_session.scalars(
        select(ModelVersion).where(ModelVersion.name == ACTIVE)
    )
    assert len(list(versions)) == 1


@pytest.mark.usefixtures("gameweek_1_played", "saved_history")
async def test_the_next_gameweek_gets_its_own_run_and_model(
    db_session: AsyncSession,
    history_store: HistoryStore,
    model_store: ModelStore,
    s3: BaseClient,
    history: pd.DataFrame,
) -> None:
    await train(db_session, history_store, model_store, NOW)
    next_gameweek = TRAINED_GAMEWEEKS + 1
    rows = history[
        (history["season"] == SEASON) & (history["gameweek"] == next_gameweek)
    ]
    history_store.write_gameweek(SEASON, next_gameweek, rows)

    await train(db_session, history_store, model_store, NOW)

    runs = await training_runs(db_session)
    assert [run.last_gameweek for run in runs] == [TRAINED_GAMEWEEKS, next_gameweek]
    assert runs[1].row_count == runs[0].row_count + len(rows)
    assert model_keys(s3) == [
        f"ml/models/{ACTIVE}/2026-27/gw3.joblib",
        f"ml/models/{ACTIVE}/2026-27/gw4.joblib",
    ]


@pytest.mark.usefixtures("gameweek_1_played", "saved_history")
@pytest.mark.parametrize("time_left", [timedelta(hours=5), timedelta(days=2)])
async def test_nothing_is_trained_while_a_fixture_is_unfinished(
    db_session: AsyncSession,
    history_store: HistoryStore,
    model_store: ModelStore,
    s3: BaseClient,
    time_left: timedelta,
) -> None:
    await update_fixture(db_session, 10, finished=False)
    await set_next_deadline(db_session, NOW + time_left)

    await train(db_session, history_store, model_store, NOW)

    assert await training_runs(db_session) == []
    assert model_keys(s3) == []


@pytest.mark.usefixtures("gameweek_1_played")
async def test_training_without_a_saved_history_fails_and_stores_nothing(
    db_session: AsyncSession,
    history_store: HistoryStore,
    model_store: ModelStore,
    s3: BaseClient,
) -> None:
    with pytest.raises(HistoryStoreError):
        await train(db_session, history_store, model_store, NOW)

    assert await training_runs(db_session) == []
    assert model_keys(s3) == []
