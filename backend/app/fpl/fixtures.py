"""Typed model of FPL's `fixtures` response."""

from pydantic import AwareDatetime, BaseModel, Field, TypeAdapter, ValidationError

from app.fpl.bootstrap import describe_problems
from app.fpl.errors import FplShapeError


class Fixture(BaseModel):
    id: int
    gameweek_id: int | None = Field(validation_alias="event")
    kickoff_time: AwareDatetime | None
    home_club_id: int = Field(validation_alias="team_h")
    away_club_id: int = Field(validation_alias="team_a")
    home_score: int | None = Field(validation_alias="team_h_score")
    away_score: int | None = Field(validation_alias="team_a_score")
    started: bool | None
    finished: bool | None
    home_difficulty: int = Field(validation_alias="team_h_difficulty")
    away_difficulty: int = Field(validation_alias="team_a_difficulty")


FIXTURE_LIST = TypeAdapter(list[Fixture])


def parse_fixtures(raw: bytes) -> list[Fixture]:
    try:
        return FIXTURE_LIST.validate_json(raw)
    except ValidationError as error:
        raise FplShapeError(
            f"FPL response has an unexpected shape: {describe_problems(error)}"
        ) from error
