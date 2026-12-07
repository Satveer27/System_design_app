"""Typed models of FPL's `bootstrap-static` response."""

from enum import IntEnum
from typing import Annotated, Any, Literal

from pydantic import AwareDatetime, BaseModel, BeforeValidator, Field, ValidationError

from app.fpl.errors import FplShapeError


def null_as_zero(value: Any) -> Any:
    return 0 if value is None else value


ImageCode = Annotated[int, BeforeValidator(null_as_zero)]


class Position(IntEnum):
    GOALKEEPER = 1
    DEFENDER = 2
    MIDFIELDER = 3
    FORWARD = 4


class Club(BaseModel):
    id: int
    code: ImageCode = 0
    name: str
    short_name: str


class Gameweek(BaseModel):
    id: int
    deadline_time: AwareDatetime
    is_current: bool
    is_next: bool
    finished: bool
    data_checked: bool


class Player(BaseModel):
    id: int
    code: ImageCode = 0
    first_name: str
    second_name: str
    web_name: str
    club_id: int = Field(validation_alias="team")
    position: Position = Field(validation_alias="element_type")
    now_cost: int  # tenths of £1m
    cost_change_start: int  # tenths of £1m
    status: Literal["a", "d", "i", "s", "u", "n"]
    news: str
    chance_of_playing_next_round: int | None
    selected_by_percent: float
    form: float
    ep_next: float | None
    total_points: int
    minutes: int
    goals_scored: int
    assists: int
    clean_sheets: int
    goals_conceded: int
    saves: int
    bonus: int
    bps: int
    expected_goals: float
    expected_assists: float


class Bootstrap(BaseModel):
    clubs: list[Club] = Field(validation_alias="teams")
    gameweeks: list[Gameweek] = Field(validation_alias="events")
    players: list[Player] = Field(validation_alias="elements")


def parse_bootstrap(raw: bytes) -> Bootstrap:
    try:
        return Bootstrap.model_validate_json(raw)
    except ValidationError as error:
        raise FplShapeError(
            f"FPL response has an unexpected shape: {describe_problems(error)}"
        ) from error


def describe_problems(error: ValidationError) -> str:
    """Each broken field once, with FPL's name for it and without list positions."""
    problems = []
    for detail in error.errors():
        names = [part for part in detail["loc"] if isinstance(part, str)]
        field = ".".join(names) or "response"
        problems.append(f"{field}: {detail['msg']}")
    return "; ".join(dict.fromkeys(problems))
