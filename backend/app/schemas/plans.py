from datetime import datetime
from typing import Annotated, Literal, Self

from pydantic import BaseModel, Field, model_validator

from app.rules.squad import Slot
from app.rules.transfers import Chip

PlanName = Annotated[str, Field(min_length=1, max_length=50)]
BenchOrder = Annotated[int, Field(ge=1, le=4)]
MAX_PLANS_PER_GAMEWEEK = 5


class PlanPlayer(BaseModel):
    player_id: int
    slot: Slot
    bench_order: BenchOrder | None

    @model_validator(mode="after")
    def bench_order_matches_slot(self) -> Self:
        if (self.slot is Slot.BENCH) != (self.bench_order is not None):
            raise ValueError("Only bench players have a bench_order")
        return self


class PlanProblem(BaseModel):
    code: str
    message: str


class PlanValidation(BaseModel):
    valid: bool
    budget_remaining: float
    problems: list[PlanProblem]


class Transfers(BaseModel):
    count: int
    free: int
    cost_points: int


class Plan(BaseModel):
    id: int
    gameweek: int
    name: str
    players: list[PlanPlayer]
    captain_id: int | None
    vice_captain_id: int | None
    validation: PlanValidation
    transfers: Transfers | None
    chip: Chip | None
    fpl_expected_points_total: float
    data_updated_at: datetime | None
    created_at: datetime
    updated_at: datetime


class PlanList(BaseModel):
    items: list[Plan]
    data_updated_at: datetime | None


class PlanCreate(BaseModel):
    gameweek: Annotated[int, Field(ge=1, le=38)]
    name: PlanName
    start_from: Literal["blank", "imported_squad"]


class PlanUpdate(BaseModel):
    name: PlanName
    players: Annotated[list[PlanPlayer], Field(max_length=15)]
    captain_id: int | None
    vice_captain_id: int | None
    chip: Chip | None = None

    @model_validator(mode="after")
    def players_are_distinct(self) -> Self:
        ids = [player.player_id for player in self.players]
        if len(set(ids)) != len(ids):
            raise ValueError("A player can only appear once")
        orders = [p.bench_order for p in self.players if p.bench_order is not None]
        if len(set(orders)) != len(orders):
            raise ValueError("Each bench_order can only be used once")
        return self
