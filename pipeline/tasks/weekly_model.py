"""Steps of the weekly model job: decides whether a gameweek has ended, saves its rows
to the training history, trains and checks the model, predicts the next gameweek and
picks its teams."""

import asyncio
import enum
from collections.abc import Awaitable, Callable
from datetime import datetime, timedelta
from typing import Any

import numpy as np
import pandas as pd
from app.config import S3Settings
from app.db import engine
from app.models import (
    Club,
    ExpectedPointsSnapshot,
    Fixture,
    Gameweek,
    ModelVersion,
    Player,
    PlayerFixtureStats,
    PredictedTeam,
    Prediction,
    TeamKind,
    TrainingRun,
)
from sqlalchemy import and_, delete, exists, false, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from ml import model, teams
from ml.checks import check_predictions
from ml.history import (
    CURRENT_SEASON,
    HISTORY_CLUB_NAMES,
    HISTORY_COLUMNS,
    STAT_COLUMNS,
)
from ml.history_store import HistoryStore
from ml.model_store import ModelStore
from ml.points import POSITIONS
from tasks.alerts import send_alert
from tasks.raw_store import utc_now

NO_TRAINING_BEFORE_DEADLINE = timedelta(hours=6)
STATS_NOT_STORED = ["own_goals", "penalties_saved", "penalties_missed"]
STORED_STATS = [stat for stat in STAT_COLUMNS if stat not in STATS_NOT_STORED]
DECIMAL_COLUMNS = [
    "price",
    "team_h_score",
    "team_a_score",
    *(stat for stat in STORED_STATS if stat != "total_points"),
]
SHORT_POSITION = {position: short for short, position in POSITIONS.items()}
# The history, upcoming fixtures and player availability that `model.predict` takes.
Inputs = tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]


class Decision(enum.Enum):
    """What the job does this hour."""

    STOP = "stop"
    TRAIN = "train"
    PREDICT_ONLY = "predict_only"


async def open_gameweek(session: AsyncSession, now: datetime) -> Gameweek | None:
    """The next gameweek, unless its deadline has passed."""
    return await session.scalar(
        select(Gameweek).where(Gameweek.is_next, Gameweek.deadline_time > now)
    )


async def check_gameweek(session: AsyncSession, now: datetime) -> Decision:
    """Stops if the next gameweek is predicted, its deadline has passed or there is
    none. Trains if the current gameweek has ended. Predicts without training if the
    next deadline is under six hours away. Otherwise stops."""
    upcoming = await open_gameweek(session, now)
    if upcoming is None or await is_predicted(session, upcoming.id):
        return Decision.STOP
    current = await session.scalar(select(Gameweek.id).where(Gameweek.is_current))
    if current is not None and await has_ended(session, current):
        return Decision.TRAIN
    if upcoming.deadline_time - now < NO_TRAINING_BEFORE_DEADLINE:
        return Decision.PREDICT_ONLY
    return Decision.STOP


async def is_predicted(session: AsyncSession, gameweek: int) -> bool:
    return bool(
        await session.scalar(
            select(
                exists().where(
                    Prediction.season == CURRENT_SEASON, Prediction.gameweek == gameweek
                )
            )
        )
    )


async def lacks_teams(session: AsyncSession, now: datetime) -> bool:
    """Whether the next gameweek is predicted, has no teams and can still get them."""
    upcoming = await open_gameweek(session, now)
    if upcoming is None or not await is_predicted(session, upcoming.id):
        return False
    return not await session.scalar(
        select(
            exists().where(
                PredictedTeam.season == CURRENT_SEASON,
                PredictedTeam.gameweek == upcoming.id,
            )
        )
    )


async def has_ended(session: AsyncSession, gameweek: int) -> bool:
    """Whether the gameweek has fixtures and each is finished with its final stats
    stored: a player of the fixture has bonus points."""
    has_bonus = exists().where(
        PlayerFixtureStats.fixture_id == Fixture.id, PlayerFixtureStats.bonus > 0
    )
    fixtures = await session.execute(
        select(Fixture.finished, has_bonus).where(Fixture.gameweek_id == gameweek)
    )
    done = [bool(finished and final) for finished, final in fixtures]
    return bool(done) and all(done)


async def goes_on(session: AsyncSession, now: datetime) -> bool:
    """Whether the tasks after `check_gameweek` run."""
    if await check_gameweek(session, now) is not Decision.STOP:
        return True
    return await lacks_teams(session, now)


async def save_history(
    session: AsyncSession, store: HistoryStore, now: datetime
) -> None:
    """Writes the rows of the current gameweek and the one before it, replacing their
    files. Does nothing unless the current gameweek has ended."""
    if await check_gameweek(session, now) is not Decision.TRAIN:
        return
    current_gameweek = await session.execute(
        select(Gameweek.id).where(Gameweek.is_current)
    )
    current = current_gameweek.scalar_one()
    for gameweek in (current - 1, current):
        rows = await gameweek_rows(session, gameweek)
        if not rows.empty:
            store.write_gameweek(CURRENT_SEASON, gameweek, rows)


async def gameweek_rows(session: AsyncSession, gameweek: int) -> pd.DataFrame:
    """One row per player per finished fixture of the gameweek, in the format of
    `ml.history`. The price is the one saved before the deadline, or the price now.
    A player is ruled out if his prediction for the gameweek is marked so."""
    snapshot = and_(
        ExpectedPointsSnapshot.player_id == Player.id,
        ExpectedPointsSnapshot.gameweek_id == Fixture.gameweek_id,
    )
    prediction = and_(
        Prediction.season == CURRENT_SEASON,
        Prediction.gameweek == Fixture.gameweek_id,
        Prediction.code == Player.code,
    )
    result = await session.execute(
        select(
            Fixture.gameweek_id.label("gameweek"),
            Fixture.id.label("fixture"),
            Player.id,
            Player.code,
            (Player.first_name + " " + Player.second_name).label("name"),
            Player.position,
            Club.name.label("club"),
            PlayerFixtureStats.was_home,
            Fixture.kickoff_time,
            func.coalesce(ExpectedPointsSnapshot.price, Player.price).label("price"),
            Fixture.home_score.label("team_h_score"),
            Fixture.away_score.label("team_a_score"),
            Fixture.home_difficulty.label("team_h_difficulty"),
            Fixture.away_difficulty.label("team_a_difficulty"),
            func.coalesce(Prediction.ruled_out, false()).label("ruled_out"),
            *(getattr(PlayerFixtureStats, stat) for stat in STORED_STATS),
        )
        .select_from(PlayerFixtureStats)
        .join(Fixture, Fixture.id == PlayerFixtureStats.fixture_id)
        .join(Player, Player.id == PlayerFixtureStats.player_id)
        .join(Club, Club.id == PlayerFixtureStats.club_id)
        .outerjoin(ExpectedPointsSnapshot, snapshot)
        .outerjoin(Prediction, prediction)
        .where(Fixture.gameweek_id == gameweek, Fixture.finished.is_(True))
        .order_by(Fixture.id, Player.id)
    )
    rows = pd.DataFrame(result.all(), columns=list(result.keys()))
    own_difficulty = rows["team_h_difficulty"].where(
        rows["was_home"], rows["team_a_difficulty"]
    )
    rows = rows.assign(
        season=CURRENT_SEASON,
        position=rows["position"].map(SHORT_POSITION),
        club=rows["club"].replace(HISTORY_CLUB_NAMES),
        fpl_difficulty=own_difficulty,
        **dict.fromkeys(STATS_NOT_STORED, np.nan),
    )
    return rows.astype(dict.fromkeys(DECIMAL_COLUMNS, float))[HISTORY_COLUMNS]


async def train(
    session: AsyncSession,
    history_store: HistoryStore,
    model_store: ModelStore,
    now: datetime,
) -> None:
    """Trains the active model version on every saved row, saves the model and stores
    its training run, then commits. A run for the same last gameweek is updated.
    Does nothing unless the current gameweek has ended."""
    if await check_gameweek(session, now) is not Decision.TRAIN:
        return
    history = history_store.read_all()
    last_row = history.iloc[-1]
    season, gameweek = str(last_row["season"]), int(last_row["gameweek"])
    key = model_store.save(model.train(history), model.VERSION, season, gameweek)

    version = await active_model_version(session)
    run = await session.scalar(
        select(TrainingRun).where(
            TrainingRun.model_version_id == version.id,
            TrainingRun.season == season,
            TrainingRun.last_gameweek == gameweek,
        )
    )
    if run is None:
        run = TrainingRun(
            model_version_id=version.id, season=season, last_gameweek=gameweek
        )
        session.add(run)
    run.row_count = len(history)
    run.model_s3_key = key
    run.trained_at = now
    await session.commit()


async def active_model_version(session: AsyncSession) -> ModelVersion:
    """The stored row of the model version in `ml.model`, added if it is missing."""
    version = await session.scalar(
        select(ModelVersion).where(ModelVersion.name == model.VERSION)
    )
    if version is None:
        version = ModelVersion(
            name=model.VERSION,
            summary=model.SUMMARY,
            released_on=model.RELEASED_ON,
            results={},
        )
        session.add(version)
        await session.flush()
    return version


async def check_model(
    session: AsyncSession,
    history_store: HistoryStore,
    model_store: ModelStore,
    now: datetime,
) -> int | None:
    """The id of the newest training run of the active model version whose predictions
    for the next gameweek pass the checks. Alerts on Discord if a newer run fails them
    and raises ValueError if every run does. None if there is nothing to predict."""
    if await check_gameweek(session, now) is Decision.STOP:
        return None
    inputs = await next_gameweek_inputs(session, history_store)
    failures: list[str] = []
    for run in await training_runs_newest_first(session):
        try:
            checked_predictions(model_store.load(run.model_s3_key), inputs)
        except ValueError as error:
            failures.append(
                f"The model trained up to {run.season} gameweek {run.last_gameweek} "
                f"failed the checks: {error}"
            )
            continue
        if failures:
            used = (
                f"Using the one trained up to {run.season} "
                f"gameweek {run.last_gameweek}."
            )
            send_alert("\n".join([*failures, used]))
        return run.id
    raise ValueError(
        "\n".join([f"No training run of {model.VERSION} can be used", *failures])
    )


async def training_runs_newest_first(session: AsyncSession) -> list[TrainingRun]:
    """The training runs of the active model version."""
    runs = await session.scalars(
        select(TrainingRun)
        .join(ModelVersion, ModelVersion.id == TrainingRun.model_version_id)
        .where(ModelVersion.name == model.VERSION)
        .order_by(TrainingRun.season.desc(), TrainingRun.last_gameweek.desc())
    )
    return list(runs)


async def next_gameweek_inputs(
    session: AsyncSession, history_store: HistoryStore
) -> Inputs:
    next_gameweek = await session.execute(select(Gameweek.id).where(Gameweek.is_next))
    gameweek = next_gameweek.scalar_one()
    clubs = await session.execute(select(Club.id, Club.name))
    club_names = {
        club_id: HISTORY_CLUB_NAMES.get(name, name) for club_id, name in clubs
    }
    return (
        history_store.read_all(),
        await upcoming_fixtures(session, gameweek, club_names),
        await player_availability(session, club_names),
    )


async def upcoming_fixtures(
    session: AsyncSession, gameweek: int, club_names: dict[int, str]
) -> pd.DataFrame:
    """One row per club per fixture of the gameweek."""
    fixtures = await session.scalars(
        select(Fixture).where(Fixture.gameweek_id == gameweek).order_by(Fixture.id)
    )
    return pd.DataFrame(
        {
            "season": CURRENT_SEASON,
            "gameweek": gameweek,
            "fixture": fixture.id,
            "club": club_names[club_id],
            "was_home": was_home,
            "kickoff_time": fixture.kickoff_time,
            "fpl_difficulty": difficulty,
        }
        for fixture in fixtures
        for club_id, was_home, difficulty in (
            (fixture.home_club_id, True, fixture.home_difficulty),
            (fixture.away_club_id, False, fixture.away_difficulty),
        )
    )


async def player_availability(
    session: AsyncSession, club_names: dict[int, str]
) -> pd.DataFrame:
    """Every player's position, club and whether FPL rules him out."""
    players = await session.scalars(select(Player).order_by(Player.code))
    return pd.DataFrame(
        {
            "code": player.code,
            "position": SHORT_POSITION[player.position],
            "club": club_names[player.club_id],
            "ruled_out": is_ruled_out(player),
        }
        for player in players
    )


def is_ruled_out(player: Player) -> bool:
    """Whether the player is not available and has no chance of playing."""
    return player.status != "a" and player.chance_of_playing_next_round == 0


def checked_predictions(fitted: model.Model, inputs: Inputs) -> pd.DataFrame:
    predictions = model.predict(fitted, *inputs)
    check_predictions(predictions)
    return predictions


async def predict(
    session: AsyncSession,
    history_store: HistoryStore,
    model_store: ModelStore,
    training_run_id: int | None,
    clock: Callable[[], datetime],
) -> None:
    """Stores the training run's prediction of every player with a fixture in the next
    gameweek, then commits if its deadline is still ahead. Does nothing without a run
    or if there is nothing to predict."""
    now = clock()
    if training_run_id is None or await check_gameweek(session, now) is Decision.STOP:
        return
    run = await session.get_one(TrainingRun, training_run_id)
    inputs = await next_gameweek_inputs(session, history_store)
    predictions = checked_predictions(model_store.load(run.model_s3_key), inputs)
    players = {player.code: player for player in await session.scalars(select(Player))}
    session.add_all(
        prediction_of(players[values["code"]], values, run.id, now)
        for values in predictions.to_dict("records")
    )
    gameweek = int(predictions["gameweek"].iloc[0])
    await commit_before_deadline(session, gameweek, clock)


def prediction_of(
    player: Player, values: dict[str, Any], training_run_id: int, now: datetime
) -> Prediction:
    """A stored prediction from a player's row of `model.predict`."""
    predicted = {
        name: value
        for name, value in values.items()
        if name in Prediction.__table__.columns
    }
    return Prediction(
        **predicted,
        player_id=player.id,
        club_id=player.club_id,
        position=player.position,
        price=player.price,
        ruled_out=is_ruled_out(player),
        training_run_id=training_run_id,
        predicted_at=now,
    )


async def pick_teams(session: AsyncSession, clock: Callable[[], datetime]) -> None:
    """Replaces the next gameweek's teams with ones picked from its predictions, then
    commits if its deadline is still ahead. Does nothing without predictions or after
    the deadline."""
    upcoming = await open_gameweek(session, clock())
    if upcoming is None or not await is_predicted(session, upcoming.id):
        return
    players = await predicted_players(session, upcoming.id)
    picked = {
        TeamKind.TEAM_OF_THE_WEEK: teams.team_of_the_week(players),
        TeamKind.BEST_SQUAD: teams.best_squad(players),
    }
    await session.execute(
        delete(PredictedTeam).where(
            PredictedTeam.season == CURRENT_SEASON,
            PredictedTeam.gameweek == upcoming.id,
        )
    )
    session.add_all(
        PredictedTeam(
            season=CURRENT_SEASON,
            gameweek=upcoming.id,
            team=team,
            code=player["code"],
            starts=player["starts"],
            is_captain=player["is_captain"],
        )
        for team, chosen in picked.items()
        for player in chosen.to_dict("records")
    )
    await commit_before_deadline(session, upcoming.id, clock)


async def commit_before_deadline(
    session: AsyncSession, gameweek: int, clock: Callable[[], datetime]
) -> None:
    """Writes the pending rows, then commits them if the gameweek's deadline is still
    ahead and rolls them back otherwise."""
    await session.flush()
    deadline = await session.execute(
        select(Gameweek.deadline_time).where(Gameweek.id == gameweek)
    )
    if clock() < deadline.scalar_one():
        await session.commit()
    else:
        await session.rollback()


async def predicted_players(session: AsyncSession, gameweek: int) -> pd.DataFrame:
    """The gameweek's predictions in the format of `ml.teams`."""
    predictions = await session.scalars(
        select(Prediction)
        .where(Prediction.season == CURRENT_SEASON, Prediction.gameweek == gameweek)
        .order_by(Prediction.code)
    )
    return pd.DataFrame(
        {
            "code": prediction.code,
            "position": SHORT_POSITION[prediction.position],
            "club": prediction.club_id,
            "price": float(prediction.price),
            "expected_points": float(prediction.expected_points),
        }
        for prediction in predictions
    )


def run_with_database[T](step: Callable[[AsyncSession], Awaitable[T]]) -> T:
    """Runs a step with a new database session."""

    async def run() -> T:
        try:
            async with AsyncSession(engine, expire_on_commit=False) as session:
                return await step(session)
        finally:
            await engine.dispose()

    return asyncio.run(run())


def check_gameweek_task() -> bool:
    return run_with_database(lambda session: goes_on(session, utc_now()))


def save_history_task() -> None:
    history_store = HistoryStore(S3Settings())
    run_with_database(lambda session: save_history(session, history_store, utc_now()))


def train_task() -> None:
    settings = S3Settings()
    history_store, model_store = HistoryStore(settings), ModelStore(settings)
    run_with_database(
        lambda session: train(session, history_store, model_store, utc_now())
    )


def check_model_task() -> int | None:
    settings = S3Settings()
    history_store, model_store = HistoryStore(settings), ModelStore(settings)
    return run_with_database(
        lambda session: check_model(session, history_store, model_store, utc_now())
    )


def predict_task(training_run_id: int | None) -> None:
    settings = S3Settings()
    history_store, model_store = HistoryStore(settings), ModelStore(settings)
    run_with_database(
        lambda session: predict(
            session, history_store, model_store, training_run_id, utc_now
        )
    )


def pick_teams_task() -> None:
    run_with_database(lambda session: pick_teams(session, utc_now))
