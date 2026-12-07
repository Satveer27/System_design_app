from datetime import datetime
from typing import Literal

from pydantic import BaseModel

from app.schemas.image_code import ImageCode


class TableClub(BaseModel):
    id: int
    code: ImageCode
    name: str
    short_name: str


class TableRow(BaseModel):
    position: int
    previous_position: int | None
    movement: int
    club: TableClub
    played: int
    won: int
    drawn: int
    lost: int
    goals_for: int
    goals_against: int
    goal_difference: int
    points: int
    form: list[Literal["W", "D", "L"]]
    xg_for: float
    xg_against: float


class LeagueTable(BaseModel):
    as_of_gameweek: int
    rows: list[TableRow]
    data_updated_at: datetime | None
