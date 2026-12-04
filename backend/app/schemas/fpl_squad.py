from typing import Annotated

from pydantic import BaseModel, Field

from app.schemas.plans import PlanPlayer

FreeTransfers = Annotated[int, Field(ge=1, le=5)]


class FplSquadPlayer(PlanPlayer):
    purchase_price: float | None
    selling_price: float


class FplSquad(BaseModel):
    gameweek: int
    source_gameweek: int
    players: list[FplSquadPlayer]
    captain_id: int
    vice_captain_id: int
    bank: float
    free_transfers: int
    budget_exact: bool


class FreeTransfersUpdate(BaseModel):
    free_transfers: FreeTransfers
