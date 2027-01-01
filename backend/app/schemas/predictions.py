from datetime import datetime
from enum import StrEnum

from pydantic import BaseModel

from app.schemas.players import PlayerSummary


class PredictionSort(StrEnum):
    EXPECTED_POINTS = "expected_points"
    GOALS = "goals"
    ASSISTS = "assists"
    SAVES = "saves"


class PointsParts(BaseModel):
    playing: float
    goals: float
    assists: float
    clean_sheet: float
    saves: float
    goals_conceded: float
    bonus: float
    defensive_contribution: float
    cards: float


class PlayerPrediction(BaseModel):
    player: PlayerSummary
    expected_points: float
    ruled_out: bool
    expected_goals: float
    expected_assists: float
    expected_saves: float
    clean_sheet_chance: float
    parts: PointsParts


class PredictedGameweek(BaseModel):
    gameweek: int
    deadline_time: datetime
    locked: bool
    model_version: str


class PredictionList(PredictedGameweek):
    predicted_at: datetime
    players: list[PlayerPrediction]
    data_updated_at: datetime | None


class PlayerPredictionDetail(PredictedGameweek):
    prediction: PlayerPrediction


class TeamPlayer(BaseModel):
    player: PlayerSummary
    expected_points: float
    starts: bool
    is_captain: bool


class TeamOfTheWeek(BaseModel):
    expected_points: float
    players: list[TeamPlayer]


class BestSquad(BaseModel):
    expected_points: float
    price: float
    players: list[TeamPlayer]


class PredictedTeams(PredictedGameweek):
    team_of_the_week: TeamOfTheWeek
    best_squad: BestSquad
    data_updated_at: datetime | None
