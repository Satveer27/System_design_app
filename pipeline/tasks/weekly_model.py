"""Steps of the weekly model job: decides whether a gameweek has ended, saves its rows
to the training history and trains the model."""

import asyncio
import enum
from collections.abc import Awaitable, Callable
from datetime import datetime, timedelta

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
    Prediction,
    TrainingRun,
)
from sqlalchemy import and_, exists, false, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from ml.history import (
    CURRENT_SEASON,
    HISTORY_CLUB_NAMES,
    HISTORY_COLUMNS,
    STAT_COLUMNS,
)
from ml.history_store import HistoryStore
from ml.model_store import ModelStore
from ml.points import POSITIONS
from ml.versions import ACTIVE, VERSIONS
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


class Decision(enum.Enum):
    """What the job does this hour."""

    STOP = "stop"
    TRAIN = "train"
    PREDICT_ONLY = "predict_only"


async def check_gameweek(session: AsyncSession, now: datetime) -> Decision:
    """Stops if the next gameweek is predicted or there is none. Trains if the current
    gameweek has ended. Predicts without training if the next deadline is under six
    hours away. Otherwise stops."""
    upcoming = await session.scalar(select(Gameweek).where(Gameweek.is_next))
    if upcoming is None or await is_predicted(session, upcoming.id):
        return Decision.STOP
    current = await session.scalar(select(Gameweek.id).where(Gameweek.is_current))
    if current is not None and await has_ended(session, current):
        return Decision.TRAIN
    time_left = upcoming.deadline_time - now
    if timedelta(0) < time_left < NO_TRAINING_BEFORE_DEADLINE:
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
    return await check_gameweek(session, now) is not Decision.STOP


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
    fitted = VERSIONS[ACTIVE].train(history)
    key = model_store.save(fitted, ACTIVE, season, gameweek)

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
    """The stored row of the active version in `ml.versions`, added if it is missing."""
    active = VERSIONS[ACTIVE]
    version = await session.scalar(
        select(ModelVersion).where(ModelVersion.name == active.name)
    )
    if version is None:
        version = ModelVersion(
            name=active.name,
            summary=active.summary,
            released_on=active.released_on,
            results={},
        )
        session.add(version)
        await session.flush()
    return version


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
