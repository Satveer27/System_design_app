from datetime import datetime

from pydantic import BaseModel

from app.schemas.players import PlayerSummary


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
