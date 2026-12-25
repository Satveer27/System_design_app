"""Typed models of FPL's `event/{gw}/live` and `element-summary` responses."""

from decimal import Decimal

from pydantic import BaseModel, ValidationError

from app.fpl.bootstrap import describe_problems
from app.fpl.errors import FplShapeError


class MatchStats(BaseModel):
    minutes: int
    goals_scored: int
    assists: int
    clean_sheets: int
    goals_conceded: int
    saves: int
    bonus: int
    bps: int
    expected_goals: Decimal
    expected_assists: Decimal
    expected_goals_conceded: Decimal
    defensive_contribution: int
    total_points: int
    starts: int
    threat: Decimal
    creativity: Decimal
    influence: Decimal
    yellow_cards: int
    red_cards: int


class Explained(BaseModel):
    fixture: int


class LivePlayer(BaseModel):
    id: int
    stats: MatchStats
    explain: list[Explained]


class LiveGameweek(BaseModel):
    elements: list[LivePlayer]


class HistoryRow(MatchStats):
    fixture: int
    opponent_team: int
    was_home: bool


class ElementSummary(BaseModel):
    history: list[HistoryRow]


def parse_live(raw: bytes) -> LiveGameweek:
    try:
        return LiveGameweek.model_validate_json(raw)
    except ValidationError as error:
        raise shape_error(error) from error


def parse_element_summary(raw: bytes) -> ElementSummary:
    try:
        return ElementSummary.model_validate_json(raw)
    except ValidationError as error:
        raise shape_error(error) from error


def shape_error(error: ValidationError) -> FplShapeError:
    return FplShapeError(
        f"FPL response has an unexpected shape: {describe_problems(error)}"
    )
