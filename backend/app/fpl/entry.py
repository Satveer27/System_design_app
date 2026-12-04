"""Typed models of FPL's `entry/{id}` responses: the team, its picks, history and
transfers."""

from typing import Self

from pydantic import (
    AwareDatetime,
    BaseModel,
    TypeAdapter,
    ValidationError,
    model_validator,
)

from app.fpl.bootstrap import describe_problems
from app.fpl.errors import FplShapeError

FREE_HIT = "freehit"
WILDCARD = "wildcard"


class Entry(BaseModel):
    started_event: int
    current_event: int | None


class Pick(BaseModel):
    element: int
    position: int
    is_captain: bool
    is_vice_captain: bool


class EntryHistory(BaseModel):
    bank: int  # tenths of £1m


class Picks(BaseModel):
    entry_history: EntryHistory
    picks: list[Pick]

    @model_validator(mode="after")
    def has_a_full_squad_with_leaders(self) -> Self:
        positions = sorted(pick.position for pick in self.picks)
        if positions != list(range(1, 16)):
            raise ValueError("picks must fill positions 1 to 15")
        if sum(pick.is_captain for pick in self.picks) != 1:
            raise ValueError("picks must have one captain")
        if sum(pick.is_vice_captain for pick in self.picks) != 1:
            raise ValueError("picks must have one vice-captain")
        return self


class HistoryGameweek(BaseModel):
    event: int
    event_transfers: int


class PlayedChip(BaseModel):
    name: str
    event: int


class History(BaseModel):
    current: list[HistoryGameweek]
    chips: list[PlayedChip]


class Transfer(BaseModel):
    element_in: int
    element_in_cost: int  # tenths of £1m
    event: int
    time: AwareDatetime


TRANSFERS = TypeAdapter(list[Transfer])


def parse_entry(raw: bytes) -> Entry:
    try:
        return Entry.model_validate_json(raw)
    except ValidationError as error:
        raise shape_error(error) from error


def parse_picks(raw: bytes) -> Picks:
    try:
        return Picks.model_validate_json(raw)
    except ValidationError as error:
        raise shape_error(error) from error


def parse_history(raw: bytes) -> History:
    try:
        return History.model_validate_json(raw)
    except ValidationError as error:
        raise shape_error(error) from error


def parse_transfers(raw: bytes) -> list[Transfer]:
    try:
        return TRANSFERS.validate_json(raw)
    except ValidationError as error:
        raise shape_error(error) from error


def shape_error(error: ValidationError) -> FplShapeError:
    return FplShapeError(
        f"FPL response has an unexpected shape: {describe_problems(error)}"
    )
