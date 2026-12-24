from datetime import UTC, date, datetime
from decimal import Decimal

import pytest
from sqlalchemy import select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import Base
from app.fpl.bootstrap import Position
from app.models import (
    GameweekScore,
    ModelVersion,
    PredictedTeam,
    Prediction,
    ScoreSource,
    TeamKind,
    TrainingRun,
)

NOW = datetime(2026, 12, 21, 12, 0, tzinfo=UTC)
ZERO = Decimal(0)


async def add_training_run(session: AsyncSession) -> TrainingRun:
    version = ModelVersion(
        name="v1",
        summary="First model",
        released_on=date(2026, 12, 21),
        results={"backtest": {"rmse": 2.1}, "ablation": {}},
    )
    session.add(version)
    await session.flush()
    run = TrainingRun(
        model_version_id=version.id,
        season="2026-27",
        last_gameweek=10,
        row_count=5000,
        model_s3_key="models/v1.joblib",
        mlflow_run_id=None,
        trained_at=NOW,
    )
    session.add(run)
    await session.flush()
    return run


def make_prediction(run_id: int, season: str = "2026-27") -> Prediction:
    return Prediction(
        season=season,
        gameweek=11,
        code=223094,
        player_id=1,
        club_id=2,
        position=Position.MIDFIELDER,
        price=Decimal("7.5"),
        training_run_id=run_id,
        expected_points=Decimal("5.250"),
        playing_points=Decimal("2.000"),
        goals_points=Decimal("1.000"),
        assists_points=Decimal("0.500"),
        clean_sheet_points=Decimal("0.500"),
        saves_points=ZERO,
        goals_conceded_points=ZERO,
        bonus_points=Decimal("0.750"),
        defensive_contribution_points=Decimal("0.500"),
        cards_points=Decimal("-0.100"),
        expected_goals=Decimal("0.400"),
        expected_assists=Decimal("0.200"),
        expected_saves=ZERO,
        clean_sheet_chance=Decimal("0.350"),
        expected_to_play=True,
        predicted_at=NOW,
    )


async def test_training_run_stores_version_and_nullable_mlflow_id(
    db_session: AsyncSession,
) -> None:
    run = await add_training_run(db_session)
    version = await db_session.get(ModelVersion, run.model_version_id)
    assert version is not None
    assert version.results["backtest"]["rmse"] == 2.1
    assert run.mlflow_run_id is None


async def test_prediction_is_ruled_out_false_by_default(
    db_session: AsyncSession,
) -> None:
    run = await add_training_run(db_session)
    db_session.add(make_prediction(run.id))
    await db_session.flush()
    stored = await db_session.scalar(select(Prediction))
    assert stored is not None
    assert stored.ruled_out is False


async def test_prediction_is_unique_per_season_gameweek_and_code(
    db_session: AsyncSession,
) -> None:
    run = await add_training_run(db_session)
    db_session.add(make_prediction(run.id))
    await db_session.flush()
    db_session.add(make_prediction(run.id))
    with pytest.raises(IntegrityError):
        await db_session.flush()


async def test_same_player_code_can_be_predicted_in_another_season(
    db_session: AsyncSession,
) -> None:
    run = await add_training_run(db_session)
    db_session.add_all([make_prediction(run.id), make_prediction(run.id, "2027-28")])
    await db_session.flush()
    seasons = set(await db_session.scalars(select(Prediction.season)))
    assert seasons == {"2026-27", "2027-28"}


async def test_predicted_team_keeps_a_player_in_both_teams(
    db_session: AsyncSession,
) -> None:
    db_session.add_all(
        PredictedTeam(
            season="2026-27",
            gameweek=11,
            team=team,
            code=223094,
            starts=True,
            is_captain=False,
        )
        for team in TeamKind
    )
    await db_session.flush()
    stored = await db_session.scalars(text("SELECT team FROM predicted_teams"))
    assert set(stored) == {"team_of_the_week", "best_squad"}


async def test_gameweek_score_is_unique_per_source_and_backtest_flag(
    db_session: AsyncSession,
) -> None:
    def score(backtest: bool) -> GameweekScore:
        return GameweekScore(
            season="2026-27",
            gameweek=11,
            source=ScoreSource.FPL,
            backtest=backtest,
            model_version_id=None,
            players_scored=600,
            rmse=Decimal("2.100"),
            mae=Decimal("1.400"),
            team_of_the_week_points=70,
            best_squad_points=80,
            captain_points=12,
        )

    db_session.add_all([score(True), score(False)])
    await db_session.flush()
    db_session.add(score(True))
    with pytest.raises(IntegrityError):
        await db_session.flush()


def test_new_tables_have_no_foreign_key_to_fpl_tables() -> None:
    fpl_tables = {"players", "clubs", "gameweeks"}
    for name in (
        "model_versions",
        "training_runs",
        "predictions",
        "predicted_teams",
        "gameweek_scores",
    ):
        referenced = {
            key.column.table.name for key in Base.metadata.tables[name].foreign_keys
        }
        assert not referenced & fpl_tables


def test_player_fixture_stats_new_columns_are_nullable() -> None:
    table = Base.metadata.tables["player_fixture_stats"]
    for column in (
        "starts",
        "threat",
        "creativity",
        "influence",
        "yellow_cards",
        "red_cards",
    ):
        assert table.c[column].nullable
