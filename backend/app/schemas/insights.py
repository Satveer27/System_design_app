from datetime import datetime
from typing import Literal

from pydantic import BaseModel

from app.schemas.players import PlayerStatus, PlayerSummary


class PerformanceGap(BaseModel):
    player: PlayerSummary
    goal_involvements: int
    expected_goal_involvements: float
    difference: float


class OutOfForm(BaseModel):
    player: PlayerSummary
    ownership_pct: float
    points_in_window: int


class ValueRow(BaseModel):
    player: PlayerSummary
    points_in_window: int
    compared_with: float
    difference: float


class ValueByPosition(BaseModel):
    GK: list[ValueRow]
    DEF: list[ValueRow]
    MID: list[ValueRow]
    FWD: list[ValueRow]


class PerformanceInsights(BaseModel):
    window: int
    overperforming: list[PerformanceGap]
    underperforming: list[PerformanceGap]
    popular_out_of_form: list[OutOfForm]
    underrated_in_price_band: ValueByPosition
    overrated_in_price_band: ValueByPosition
    underrated_vs_position: ValueByPosition
    overrated_vs_position: ValueByPosition
    data_updated_at: datetime | None


class StepUp(BaseModel):
    player: PlayerSummary
    metric: Literal["minutes", "points"]
    recent_average: float
    season_average: float
    rise: float


class CheapBenchOption(BaseModel):
    player: PlayerSummary
    points_per_million: float


class InjuredPlayer(BaseModel):
    player: PlayerSummary
    status: PlayerStatus
    news: str
    chance_of_playing_next_round: int | None


class OpportunityInsights(BaseModel):
    step_ups: list[StepUp]
    cheap_bench: list[CheapBenchOption]
    injured: list[InjuredPlayer]
    data_updated_at: datetime | None
