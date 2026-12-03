from typing import Annotated

from pydantic import BaseModel, Field

from app.schemas.plans import PlanPlayer

FreeTransfers = Annotated[int, Field(ge=1, le=5)]


class FplSquad(BaseModel):
    gameweek: int
    players: list[PlanPlayer]
    captain_id: int
    vice_captain_id: int
    bank: float
    free_transfers: int


class FreeTransfersUpdate(BaseModel):
    free_transfers: FreeTransfers
