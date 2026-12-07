from datetime import datetime
from enum import IntEnum, StrEnum

from pydantic import BaseModel

from app.schemas.fixtures import ClubRef
from app.schemas.image_code import ImageCode


class PositionCode(StrEnum):
    GK = "GK"
    DEF = "DEF"
    MID = "MID"
    FWD = "FWD"


class PlayerStatus(StrEnum):
    AVAILABLE = "available"
    DOUBTFUL = "doubtful"
    INJURED = "injured"
    SUSPENDED = "suspended"
    UNAVAILABLE = "unavailable"


class PlayerSort(StrEnum):
    TOTAL_POINTS = "total_points"
    FORM = "form"
    PRICE = "price"
    OWNERSHIP_PCT = "ownership_pct"
    EXPECTED_GOALS = "expected_goals"
    EXPECTED_ASSISTS = "expected_assists"
    FPL_EXPECTED_POINTS_NEXT = "fpl_expected_points_next"
    GOALS_SCORED = "goals_scored"
    ASSISTS = "assists"
    GOAL_INVOLVEMENTS = "goal_involvements"
    CLEAN_SHEETS = "clean_sheets"
    GOALS_CONCEDED = "goals_conceded"
    SAVES = "saves"
    BONUS = "bonus"
    MINUTES = "minutes"
    BPS = "bps"


class SortOrder(StrEnum):
    ASC = "asc"
    DESC = "desc"


class TopBy(StrEnum):
    TOTAL_POINTS = "total_points"
    FORM = "form"


class TopLimit(IntEnum):
    FIVE = 5
    TEN = 10


class ClubSummary(BaseModel):
    id: int
    code: ImageCode
    name: str
    short_name: str


class PlayerSummary(BaseModel):
    id: int
    code: ImageCode
    web_name: str
    first_name: str
    second_name: str
    club: ClubSummary
    position: PositionCode
    price: float
    total_points: int
    form: float
    ownership_pct: float
    expected_goals: float
    expected_assists: float
    goals_scored: int
    assists: int
    clean_sheets: int
    goals_conceded: int
    saves: int
    bonus: int
    minutes: int
    bps: int
    status: PlayerStatus
    news: str
    chance_of_playing_next_round: int | None
    fpl_expected_points_next: float | None


class PlayerList(BaseModel):
    items: list[PlayerSummary]
    total: int
    data_updated_at: datetime | None


class TopPlayers(BaseModel):
    GK: list[PlayerSummary]
    DEF: list[PlayerSummary]
    MID: list[PlayerSummary]
    FWD: list[PlayerSummary]
    data_updated_at: datetime | None


class SeasonTotals(BaseModel):
    minutes: int
    goals: int
    assists: int
    clean_sheets: int
    saves: int
    bonus: int
    bps: int
    expected_goals: float
    expected_assists: float


class PlayerMatch(BaseModel):
    gameweek: int
    fixture_id: int
    opponent: ClubRef
    was_home: bool
    minutes: int
    total_points: int
    bps: int
    goals: int
    assists: int
    expected_goals: float
    expected_assists: float


class UpcomingFixture(BaseModel):
    """A blank gameweek has only `gameweek` set; the other fields are null."""

    gameweek: int
    opponent: ClubRef | None
    was_home: bool | None
    difficulty: int | None
    kickoff_time: datetime | None


class PlayerDetail(PlayerSummary):
    season: SeasonTotals
    gameweeks: list[PlayerMatch]
    best_match: PlayerMatch | None
    worst_match: PlayerMatch | None
    upcoming: list[UpcomingFixture]
    data_updated_at: datetime | None
