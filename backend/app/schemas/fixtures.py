from datetime import datetime

from pydantic import BaseModel

from app.schemas.image_code import ImageCode


class ClubRef(BaseModel):
    id: int
    code: ImageCode
    short_name: str


class DifficultyFixture(BaseModel):
    opponent: ClubRef
    was_home: bool
    difficulty: int


class DifficultyCell(BaseModel):
    gameweek: int
    fixtures: list[DifficultyFixture]


class ClubDifficulty(BaseModel):
    club: ClubRef
    cells: list[DifficultyCell]


class DifficultyGrid(BaseModel):
    gameweeks: list[int]
    clubs: list[ClubDifficulty]
    data_updated_at: datetime | None


class GameweekFixture(BaseModel):
    id: int
    kickoff_time: datetime | None
    home: ClubRef
    away: ClubRef
    home_score: int | None
    away_score: int | None
    started: bool | None
    finished: bool | None
    home_difficulty: int
    away_difficulty: int


class GameweekFixtures(BaseModel):
    gameweek: int
    deadline_time: datetime
    fixtures: list[GameweekFixture]
    data_updated_at: datetime | None
