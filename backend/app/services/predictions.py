from dataclasses import dataclass
from datetime import UTC, datetime
from decimal import Decimal

from sqlalchemy import ColumnElement, Row, Select, and_, case, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import InstrumentedAttribute

from app.models import (
    Club,
    Gameweek,
    ModelVersion,
    Player,
    PredictedTeam,
    Prediction,
    TeamKind,
    TrainingRun,
)
from app.schemas.players import PositionCode
from app.schemas.predictions import (
    BestSquad,
    PlayerPrediction,
    PlayerPredictionDetail,
    PointsParts,
    PredictedTeams,
    PredictionList,
    PredictionSort,
    TeamOfTheWeek,
    TeamPlayer,
)
from app.services.errors import NoPredictionsError
from app.services.players import (
    POSITIONS,
    data_updated_at,
    name_contains,
    player_summary,
)

SORT_COLUMNS: dict[PredictionSort, InstrumentedAttribute[Decimal]] = {
    PredictionSort.EXPECTED_POINTS: Prediction.expected_points,
    PredictionSort.GOALS: Prediction.expected_goals,
    PredictionSort.ASSISTS: Prediction.expected_assists,
    PredictionSort.SAVES: Prediction.expected_saves,
}
POSITION_ORDER = list(POSITIONS.values())


@dataclass(frozen=True)
class LatestGameweek:
    season: str
    gameweek: int
    deadline_time: datetime
    is_next: bool
    model_version: str
    predicted_at: datetime

    @property
    def locked(self) -> bool:
        """True unless this is the next gameweek and its deadline is ahead."""
        return not self.is_next or self.deadline_time <= datetime.now(UTC)


async def list_predictions(
    session: AsyncSession,
    *,
    position: PositionCode | None,
    club_id: int | None,
    search: str | None,
    sort: PredictionSort,
    limit: int | None,
) -> PredictionList:
    latest = await latest_gameweek(session)
    query = player_predictions(latest)
    if position is not None:
        query = query.where(Player.position == POSITIONS[position])
    if club_id is not None:
        query = query.where(Player.club_id == club_id)
    if search is not None:
        query = query.where(name_contains(search))
    rows = await session.execute(
        query.order_by(highest_first(sort), Player.id).limit(limit)
    )
    return PredictionList(
        gameweek=latest.gameweek,
        deadline_time=latest.deadline_time,
        locked=latest.locked,
        model_version=latest.model_version,
        predicted_at=latest.predicted_at,
        players=[player_prediction(*row) for row in rows],
        data_updated_at=await data_updated_at(session),
    )


async def get_player_prediction(
    session: AsyncSession, player_id: int
) -> PlayerPredictionDetail:
    latest = await latest_gameweek(session)
    query = player_predictions(latest).where(Player.id == player_id)
    row = (await session.execute(query)).one_or_none()
    if row is None:
        raise NoPredictionsError
    return PlayerPredictionDetail(
        gameweek=latest.gameweek,
        deadline_time=latest.deadline_time,
        locked=latest.locked,
        model_version=latest.model_version,
        prediction=player_prediction(*row),
    )


async def predicted_teams(session: AsyncSession) -> PredictedTeams:
    """Both teams of the latest predicted gameweek, starters first, by position."""
    latest = await latest_gameweek(session)
    query = (
        player_predictions(latest)
        .add_columns(PredictedTeam)
        .join(
            PredictedTeam,
            and_(
                PredictedTeam.season == Prediction.season,
                PredictedTeam.gameweek == Prediction.gameweek,
                PredictedTeam.code == Prediction.code,
            ),
        )
    )
    rows = sorted(await session.execute(query), key=team_order)
    if not rows:
        raise NoPredictionsError
    team_of_the_week = rows_of_team(rows, TeamKind.TEAM_OF_THE_WEEK)
    best_squad = rows_of_team(rows, TeamKind.BEST_SQUAD)
    return PredictedTeams(
        gameweek=latest.gameweek,
        deadline_time=latest.deadline_time,
        locked=latest.locked,
        model_version=latest.model_version,
        team_of_the_week=TeamOfTheWeek(
            expected_points=starting_points(team_of_the_week),
            players=[team_player(*row) for row in team_of_the_week],
        ),
        best_squad=BestSquad(
            expected_points=starting_points(best_squad),
            price=sum(row.Prediction.price for row in best_squad),
            players=[team_player(*row) for row in best_squad],
        ),
        data_updated_at=await data_updated_at(session),
    )


async def latest_gameweek(session: AsyncSession) -> LatestGameweek:
    query = (
        select(
            Prediction.season,
            Prediction.gameweek,
            Gameweek.deadline_time,
            Gameweek.is_next,
            ModelVersion.name,
            Prediction.predicted_at,
        )
        .join(Gameweek, Gameweek.id == Prediction.gameweek)
        .join(TrainingRun, TrainingRun.id == Prediction.training_run_id)
        .join(ModelVersion, ModelVersion.id == TrainingRun.model_version_id)
        .order_by(
            Prediction.season.desc(),
            Prediction.gameweek.desc(),
            Prediction.predicted_at.desc(),
        )
        .limit(1)
    )
    row = (await session.execute(query)).one_or_none()
    if row is None:
        raise NoPredictionsError
    return LatestGameweek(*row)


def player_predictions(
    latest: LatestGameweek,
) -> Select[Prediction, Player, Club]:
    return (
        select(Prediction, Player, Club)
        .join(Player, Player.code == Prediction.code)
        .join(Club, Club.id == Player.club_id)
        .where(
            Prediction.season == latest.season,
            Prediction.gameweek == latest.gameweek,
        )
    )


def highest_first(sort: PredictionSort) -> ColumnElement[Decimal]:
    """Orders by the column, counting a ruled-out player as 0."""
    return case((Prediction.ruled_out, 0), else_=SORT_COLUMNS[sort]).desc()


def unless_ruled_out(prediction: Prediction, value: Decimal) -> Decimal:
    return Decimal(0) if prediction.ruled_out else value


def player_prediction(
    prediction: Prediction, player: Player, club: Club
) -> PlayerPrediction:
    parts = {
        name: unless_ruled_out(prediction, getattr(prediction, f"{name}_points"))
        for name in PointsParts.model_fields
    }
    return PlayerPrediction(
        player=player_summary(player, club),
        expected_points=unless_ruled_out(prediction, prediction.expected_points),
        ruled_out=prediction.ruled_out,
        expected_goals=unless_ruled_out(prediction, prediction.expected_goals),
        expected_assists=unless_ruled_out(prediction, prediction.expected_assists),
        expected_saves=unless_ruled_out(prediction, prediction.expected_saves),
        clean_sheet_chance=prediction.clean_sheet_chance,
        parts=PointsParts.model_validate(parts),
    )


def team_order(row: Row[Prediction, Player, Club, PredictedTeam]) -> tuple[object, ...]:
    prediction, player, _, pick = row
    return (
        not pick.starts,
        POSITION_ORDER.index(player.position),
        -unless_ruled_out(prediction, prediction.expected_points),
        player.id,
    )


def rows_of_team(
    rows: list[Row[Prediction, Player, Club, PredictedTeam]], team: TeamKind
) -> list[Row[Prediction, Player, Club, PredictedTeam]]:
    return [row for row in rows if row.PredictedTeam.team is team]


def team_player(
    prediction: Prediction, player: Player, club: Club, pick: PredictedTeam
) -> TeamPlayer:
    return TeamPlayer(
        player=player_summary(player, club),
        expected_points=unless_ruled_out(prediction, prediction.expected_points),
        starts=pick.starts,
        is_captain=pick.is_captain,
    )


def starting_points(
    rows: list[Row[Prediction, Player, Club, PredictedTeam]],
) -> Decimal:
    """The starters' expected points, with the captain's counted twice."""
    return sum(
        (
            unless_ruled_out(row.Prediction, row.Prediction.expected_points)
            * (2 if row.PredictedTeam.is_captain else 1)
            for row in rows
            if row.PredictedTeam.starts
        ),
        Decimal(0),
    )
