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


class PerformanceInsights(BaseModel):
    window: int
    overperforming: list[PerformanceGap]
    underperforming: list[PerformanceGap]
    popular_out_of_form: list[OutOfForm]
    data_updated_at: datetime | None
