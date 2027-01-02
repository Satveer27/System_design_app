"""The second half of the weekly model job: check the model, predict and pick teams."""

from collections import Counter
from collections.abc import Callable
from copy import deepcopy
from datetime import datetime, timedelta
from decimal import Decimal
from typing import Any

import pandas as pd
import pytest
from app.fpl.bootstrap import Position
from app.models import (
    Club,
    ModelVersion,
    Player,
    PredictedTeam,
    Prediction,
    TeamKind,
    TrainingRun,
)
from app.rules.squad import Slot, SquadPlayer, check_squad
from botocore.client import BaseClient
from sqlalchemy import delete, event, select, update
from sqlalchemy.ext.asyncio import AsyncSession
from test_post_gameweek import saved_fixtures
from test_weekly_model import (
    FAR_DEADLINE,
    NOW,
    SEASON,
    add_training_run,
    fpl,
    gameweek_1_played,
    history,
    history_store,
    model_store,
    players_loaded,
    saved_players,
    set_next_deadline,
    update_fixture,
)

from ml import model
from ml.history_store import HistoryStore
from ml.model_store import ModelStore
from tasks import weekly_model
from tasks.weekly_model import (
    Decision,
    check_gameweek,
    check_model,
    goes_on,
    pick_teams,
    predict,
    save_history,
)

__all__ = [
    "fpl",
    "gameweek_1_played",
    "history",
    "history_store",
    "model_store",
    "players_loaded",
]

NEXT_GAMEWEEK = 2
AFTER_DEADLINE = NOW + timedelta(days=4)
PREDICTION_COLUMNS = [column.name for column in Prediction.__table__.columns]
PARTS = [name for name in PREDICTION_COLUMNS if name.endswith("_points")]
PARTS.remove("expected_points")


def clock_at(time: datetime) -> Callable[[], datetime]:
    return lambda: time


def clock_passing_during_write(
    session: AsyncSession, passed: datetime
) -> Callable[[], datetime]:
    """A clock that reads `NOW` until the session writes rows, then `passed`."""
    time = NOW

    def advance(*_: object) -> None:
        nonlocal time
        time = passed

    event.listen(session.sync_session, "after_flush", advance)
    return lambda: time


@pytest.fixture(scope="module")
def fitted(history: pd.DataFrame) -> model.Model:
    return model.train(history[history["season"] == "2025-26"])


@pytest.fixture(scope="module")
def broken(fitted: model.Model) -> model.Model:
    """A model whose predictions have players with impossibly many points."""
    impossible = deepcopy(fitted)
    impossible.stats["goals_scored"].regression[-1].intercept_ += 10
    return impossible


@pytest.fixture
def alerts(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    sent: list[str] = []
    monkeypatch.setattr(weekly_model, "send_alert", sent.append)
    return sent


@pytest.fixture(autouse=True)
async def nothing_predicted(db_session: AsyncSession) -> None:
    await db_session.execute(delete(PredictedTeam))
    await db_session.execute(delete(Prediction))
    await db_session.execute(delete(TrainingRun))


@pytest.fixture
async def saved_history(
    db_session: AsyncSession,
    history: pd.DataFrame,
    history_store: HistoryStore,
    gameweek_1_played: None,
) -> None:
    """Last season and the ended gameweek 1 are in the history."""
    history_store.write_season("2025-26", history[history["season"] == "2025-26"])
    await save_history(db_session, history_store, NOW)


async def add_run(
    session: AsyncSession,
    store: ModelStore,
    fitted_model: model.Model,
    last_gameweek: int = 1,
) -> int:
    """A training run of the active model version whose saved model is the given one."""
    version = await weekly_model.active_model_version(session)
    key = store.save(fitted_model, model.VERSION, SEASON, last_gameweek)
    run = TrainingRun(
        model_version_id=version.id,
        season=SEASON,
        last_gameweek=last_gameweek,
        row_count=1,
        model_s3_key=key,
        trained_at=NOW,
    )
    session.add(run)
    await session.flush()
    return run.id


@pytest.fixture
async def run_id(
    db_session: AsyncSession,
    model_store: ModelStore,
    fitted: model.Model,
    saved_history: None,
) -> int:
    return await add_run(db_session, model_store, fitted)


@pytest.fixture
async def predicted(
    db_session: AsyncSession,
    history_store: HistoryStore,
    model_store: ModelStore,
    run_id: int,
) -> None:
    await predict(db_session, history_store, model_store, run_id, clock_at(NOW))


async def predictions(session: AsyncSession) -> dict[int, Prediction]:
    session.expire_all()
    rows = await session.scalars(select(Prediction).order_by(Prediction.code))
    return {row.player_id: row for row in rows}


async def stored_rows(session: AsyncSession) -> list[dict[str, Any]]:
    stored = await predictions(session)
    return [
        {name: getattr(row, name) for name in PREDICTION_COLUMNS}
        for row in stored.values()
    ]


async def teams(session: AsyncSession) -> list[tuple[Any, ...]]:
    rows = await session.execute(
        select(
            PredictedTeam.gameweek,
            PredictedTeam.team,
            PredictedTeam.code,
            PredictedTeam.starts,
            PredictedTeam.is_captain,
        )
        .where(PredictedTeam.season == SEASON)
        .order_by(PredictedTeam.gameweek, PredictedTeam.team, PredictedTeam.code)
    )
    return [tuple(row) for row in rows]


def clubs_playing(gameweek: int) -> set[int]:
    return {
        fixture[side]
        for fixture in saved_fixtures()
        if fixture["event"] == gameweek
        for side in ("team_h", "team_a")
    }


def players_of(clubs: set[int]) -> set[int]:
    return {id for id, player in saved_players().items() if player["team"] in clubs}


# check_gameweek and goes_on


@pytest.mark.usefixtures("gameweek_1_played")
async def test_a_finished_gameweek_stops_once_the_next_deadline_has_passed(
    db_session: AsyncSession,
) -> None:
    await set_next_deadline(db_session, NOW)

    assert await check_gameweek(db_session, NOW) is Decision.STOP


@pytest.mark.usefixtures("predicted")
async def test_the_later_tasks_run_while_the_teams_are_missing(
    db_session: AsyncSession,
) -> None:
    assert await check_gameweek(db_session, NOW) is Decision.STOP
    assert await goes_on(db_session, NOW)

    await pick_teams(db_session, clock_at(NOW))

    assert not await goes_on(db_session, NOW)


@pytest.mark.usefixtures("predicted")
async def test_missing_teams_are_not_waited_for_after_the_deadline(
    db_session: AsyncSession,
) -> None:
    assert not await goes_on(db_session, AFTER_DEADLINE)


# check_model


async def test_the_newest_training_run_is_used_when_its_predictions_pass(
    db_session: AsyncSession,
    history_store: HistoryStore,
    model_store: ModelStore,
    fitted: model.Model,
    alerts: list[str],
    saved_history: None,
) -> None:
    await add_run(db_session, model_store, fitted, last_gameweek=1)
    newest = await add_run(db_session, model_store, fitted, last_gameweek=2)

    used = await check_model(db_session, history_store, model_store, NOW)

    assert used == newest
    assert alerts == []


async def test_a_run_that_fails_the_checks_gives_way_to_the_one_before(
    db_session: AsyncSession,
    history_store: HistoryStore,
    model_store: ModelStore,
    fitted: model.Model,
    broken: model.Model,
    alerts: list[str],
    saved_history: None,
) -> None:
    previous = await add_run(db_session, model_store, fitted, last_gameweek=1)
    await add_run(db_session, model_store, broken, last_gameweek=2)

    used = await check_model(db_session, history_store, model_store, NOW)

    assert used == previous
    (alert,) = alerts
    assert "gameweek 2" in alert
    assert f"Using the one trained up to {SEASON} gameweek 1." in alert
    assert "above 25 points" in alert


@pytest.mark.parametrize("runs", [1, 2])
async def test_fails_when_no_training_run_passes_the_checks(
    db_session: AsyncSession,
    history_store: HistoryStore,
    model_store: ModelStore,
    broken: model.Model,
    alerts: list[str],
    saved_history: None,
    runs: int,
) -> None:
    for gameweek in range(1, runs + 1):
        await add_run(db_session, model_store, broken, last_gameweek=gameweek)

    with pytest.raises(ValueError, match="No training run"):
        await check_model(db_session, history_store, model_store, NOW)

    assert await predictions(db_session) == {}
    assert await teams(db_session) == []


async def test_fails_without_a_training_run_of_the_active_model_version(
    db_session: AsyncSession,
    history_store: HistoryStore,
    model_store: ModelStore,
    saved_history: None,
) -> None:
    await add_training_run(db_session)
    other = await db_session.scalar(
        select(ModelVersion.name).join(
            TrainingRun, TrainingRun.model_version_id == ModelVersion.id
        )
    )
    assert other != model.VERSION

    with pytest.raises(ValueError, match="No training run"):
        await check_model(db_session, history_store, model_store, NOW)


async def test_the_model_is_checked_on_the_six_hour_path(
    db_session: AsyncSession,
    history_store: HistoryStore,
    model_store: ModelStore,
    run_id: int,
) -> None:
    await update_fixture(db_session, 10, finished=False)
    await set_next_deadline(db_session, NOW + timedelta(hours=5))

    assert await check_model(db_session, history_store, model_store, NOW) == run_id


async def test_no_model_is_checked_when_there_is_nothing_to_predict(
    db_session: AsyncSession,
    history_store: HistoryStore,
    model_store: ModelStore,
    run_id: int,
) -> None:
    await update_fixture(db_session, 10, finished=False)

    assert await check_model(db_session, history_store, model_store, NOW) is None


# predict


@pytest.mark.usefixtures("predicted")
async def test_every_player_with_a_fixture_has_one_prediction(
    db_session: AsyncSession, run_id: int
) -> None:
    stored = await predictions(db_session)

    assert set(stored) == players_of(clubs_playing(NEXT_GAMEWEEK))
    for row in stored.values():
        assert (row.season, row.gameweek) == (SEASON, NEXT_GAMEWEEK)
        assert row.training_run_id == run_id
        assert row.predicted_at == NOW


@pytest.mark.usefixtures("predicted")
async def test_a_prediction_holds_what_the_model_gives_for_the_next_fixtures(
    db_session: AsyncSession,
    history_store: HistoryStore,
    fitted: model.Model,
) -> None:
    clubs = dict((await db_session.execute(select(Club.id, Club.name))).all())
    assert "Ipswich Town" in clubs.values()
    clubs = {id: name.replace("Ipswich Town", "Ipswich") for id, name in clubs.items()}
    fixtures = pd.DataFrame(
        {
            "season": SEASON,
            "gameweek": NEXT_GAMEWEEK,
            "fixture": fixture["id"],
            "club": clubs[fixture[side]],
            "was_home": side == "team_h",
            "kickoff_time": pd.Timestamp(fixture["kickoff_time"]),
            "fpl_difficulty": fixture[f"{side}_difficulty"],
        }
        for fixture in saved_fixtures()
        if fixture["event"] == NEXT_GAMEWEEK
        for side in ("team_h", "team_a")
    )
    short = {1: "GK", 2: "DEF", 3: "MID", 4: "FWD"}
    availability = pd.DataFrame(
        {
            "code": player["code"],
            "position": short[player["element_type"]],
            "club": clubs[player["team"]],
            "ruled_out": player["status"] != "a"
            and player["chance_of_playing_next_round"] == 0,
        }
        for player in saved_players().values()
    )
    expected = model.predict(
        fitted, history_store.read_all(), fixtures, availability
    ).set_index("code")

    stored = await predictions(db_session)

    for player_id, row in stored.items():
        player = saved_players()[player_id]
        assert row.code == player["code"]
        assert row.club_id == player["team"]
        assert row.position == Position(player["element_type"])
        assert row.price == Decimal(player["now_cost"]) / 10
        wanted = expected.loc[row.code]
        for column in ["expected_points", *PARTS, "expected_goals"]:
            assert float(getattr(row, column)) == pytest.approx(
                wanted[column], abs=0.0006
            )
        assert row.expected_to_play == wanted["expected_to_play"]
    assert max(row.expected_points for row in stored.values()) > 3


async def test_only_a_player_fpl_rules_out_is_marked(
    db_session: AsyncSession,
    history_store: HistoryStore,
    model_store: ModelStore,
    run_id: int,
) -> None:
    ruled_out, doubtful, gone = sorted(players_of(clubs_playing(NEXT_GAMEWEEK)))[:3]
    news = {ruled_out: ("i", 0), doubtful: ("d", 75), gone: ("u", None)}
    for player_id, (status, chance) in news.items():
        await db_session.execute(
            update(Player)
            .where(Player.id == player_id)
            .values(status=status, chance_of_playing_next_round=chance)
        )

    await predict(db_session, history_store, model_store, run_id, clock_at(NOW))

    stored = await predictions(db_session)
    assert stored[ruled_out].ruled_out
    assert stored[ruled_out].expected_points == 0
    assert not stored[doubtful].ruled_out
    assert not stored[gone].ruled_out


async def test_a_club_without_a_fixture_has_no_predictions(
    db_session: AsyncSession,
    history_store: HistoryStore,
    model_store: ModelStore,
    run_id: int,
) -> None:
    postponed = next(f for f in saved_fixtures() if f["event"] == NEXT_GAMEWEEK)
    await update_fixture(db_session, postponed["id"], gameweek_id=None)

    await predict(db_session, history_store, model_store, run_id, clock_at(NOW))

    blank = {postponed["team_h"], postponed["team_a"]}
    assert set(await predictions(db_session)) == players_of(
        clubs_playing(NEXT_GAMEWEEK) - blank
    )


async def test_a_double_gameweek_gives_one_prediction_for_both_fixtures(
    db_session: AsyncSession,
    history_store: HistoryStore,
    model_store: ModelStore,
    run_id: int,
) -> None:
    extra = next(f for f in saved_fixtures() if f["event"] == NEXT_GAMEWEEK + 1)
    await update_fixture(db_session, extra["id"], gameweek_id=NEXT_GAMEWEEK)

    await predict(db_session, history_store, model_store, run_id, clock_at(NOW))

    stored = await predictions(db_session)
    doubled = players_of({extra["team_h"], extra["team_a"]})
    assert set(stored) == players_of(clubs_playing(NEXT_GAMEWEEK))
    assert max(stored[id].playing_points for id in doubled) > 2


@pytest.mark.usefixtures("saved_history")
@pytest.mark.parametrize("missing", ["run", "time"])
async def test_nothing_is_predicted_without_a_run_or_after_the_deadline(
    db_session: AsyncSession,
    history_store: HistoryStore,
    model_store: ModelStore,
    fitted: model.Model,
    missing: str,
) -> None:
    run = await add_run(db_session, model_store, fitted)
    used, now = (None, NOW) if missing == "run" else (run, AFTER_DEADLINE)

    await predict(db_session, history_store, model_store, used, clock_at(now))

    assert await predictions(db_session) == {}


async def test_predictions_that_fail_the_checks_are_not_stored(
    db_session: AsyncSession,
    history_store: HistoryStore,
    model_store: ModelStore,
    broken: model.Model,
    saved_history: None,
) -> None:
    run = await add_run(db_session, model_store, broken)

    with pytest.raises(ValueError, match="above 25 points"):
        await predict(db_session, history_store, model_store, run, clock_at(NOW))

    assert await predictions(db_session) == {}


@pytest.mark.usefixtures("predicted")
async def test_predicting_again_changes_nothing(
    db_session: AsyncSession,
    history_store: HistoryStore,
    model_store: ModelStore,
    run_id: int,
) -> None:
    first = await stored_rows(db_session)

    later = clock_at(NOW + timedelta(hours=1))
    await predict(db_session, history_store, model_store, run_id, later)

    assert await stored_rows(db_session) == first


@pytest.mark.parametrize("passed", [FAR_DEADLINE, AFTER_DEADLINE])
async def test_no_predictions_are_stored_if_the_deadline_passes_while_predicting(
    db_session: AsyncSession,
    history_store: HistoryStore,
    model_store: ModelStore,
    run_id: int,
    passed: datetime,
) -> None:
    await db_session.commit()
    clock = clock_passing_during_write(db_session, passed)

    await predict(db_session, history_store, model_store, run_id, clock)

    assert await predictions(db_session) == {}


# pick_teams


@pytest.mark.usefixtures("predicted")
async def test_both_teams_are_stored(db_session: AsyncSession) -> None:
    await pick_teams(db_session, clock_at(NOW))

    stored = await teams(db_session)
    assert {gameweek for gameweek, *_ in stored} == {NEXT_GAMEWEEK}
    of_the_week = [row for row in stored if row[1] == TeamKind.TEAM_OF_THE_WEEK]
    squad = [row for row in stored if row[1] == TeamKind.BEST_SQUAD]
    assert len(of_the_week) == 11
    assert all(starts and not captain for *_, starts, captain in of_the_week)
    assert len(squad) == 15
    assert Counter(starts for *_, starts, _ in squad) == {True: 11, False: 4}
    assert sum(captain for *_, captain in squad) == 1

    by_code = {row.code: row for row in (await predictions(db_session)).values()}
    players = [
        SquadPlayer(
            player_id=code,
            position=by_code[code].position,
            club_id=by_code[code].club_id,
            price=by_code[code].price,
            slot=Slot.PITCH if starts else Slot.BENCH,
            bench_order=None,
        )
        for _, _, code, starts, _ in squad
    ]
    captain = next(code for _, _, code, _, is_captain in squad if is_captain)
    vice = next(
        p.player_id for p in players if p.slot is Slot.PITCH and p.player_id != captain
    )
    assert check_squad(players, captain, vice).problems == []


@pytest.mark.usefixtures("predicted")
async def test_picking_again_gives_the_same_teams(db_session: AsyncSession) -> None:
    await pick_teams(db_session, clock_at(NOW))
    first = await teams(db_session)

    await pick_teams(db_session, clock_at(NOW))

    assert await teams(db_session) == first


@pytest.mark.usefixtures("predicted")
async def test_picking_replaces_only_the_next_gameweeks_teams(
    db_session: AsyncSession,
) -> None:
    for gameweek in (1, NEXT_GAMEWEEK):
        db_session.add(
            PredictedTeam(
                season=SEASON,
                gameweek=gameweek,
                team=TeamKind.BEST_SQUAD,
                code=1,
                starts=True,
                is_captain=False,
            )
        )
    await db_session.flush()

    await pick_teams(db_session, clock_at(NOW))

    stored = await teams(db_session)
    assert [row for row in stored if row[2] == 1] == [
        (1, TeamKind.BEST_SQUAD, 1, True, False)
    ]


@pytest.mark.usefixtures("predicted")
async def test_no_teams_are_picked_after_the_deadline(
    db_session: AsyncSession,
) -> None:
    await pick_teams(db_session, clock_at(AFTER_DEADLINE))

    assert await teams(db_session) == []


@pytest.mark.usefixtures("predicted")
@pytest.mark.parametrize("passed", [FAR_DEADLINE, AFTER_DEADLINE])
async def test_teams_are_unchanged_if_the_deadline_passes_while_picking(
    db_session: AsyncSession, passed: datetime
) -> None:
    await pick_teams(db_session, clock_at(NOW))
    first = await teams(db_session)
    await db_session.execute(
        update(Prediction).values(expected_points=Prediction.code % 7)
    )
    await db_session.commit()
    clock = clock_passing_during_write(db_session, passed)

    await pick_teams(db_session, clock)

    assert await teams(db_session) == first


@pytest.mark.usefixtures("gameweek_1_played")
async def test_no_teams_are_picked_without_predictions(
    db_session: AsyncSession,
) -> None:
    await pick_teams(db_session, clock_at(NOW))

    assert await teams(db_session) == []


@pytest.mark.usefixtures("predicted")
async def test_neither_team_is_stored_when_one_cannot_be_picked(
    db_session: AsyncSession,
) -> None:
    await db_session.execute(
        delete(Prediction).where(Prediction.position == Position.GOALKEEPER)
    )

    with pytest.raises(ValueError, match="No valid Team of the Week"):
        await pick_teams(db_session, clock_at(NOW))

    assert await teams(db_session) == []


# the whole second half


async def test_checking_predicting_and_picking_again_changes_nothing(
    db_session: AsyncSession,
    history_store: HistoryStore,
    model_store: ModelStore,
    s3: BaseClient,
    run_id: int,
) -> None:
    async def second_half() -> None:
        used = await check_model(db_session, history_store, model_store, NOW)
        await predict(db_session, history_store, model_store, used, clock_at(NOW))
        await pick_teams(db_session, clock_at(NOW))

    await second_half()
    first = await stored_rows(db_session), await teams(db_session)

    await second_half()

    assert (await stored_rows(db_session), await teams(db_session)) == first
    assert first[0]
    assert first[1]
