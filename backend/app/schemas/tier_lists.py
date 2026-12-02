from datetime import datetime
from typing import Annotated, Self

from pydantic import BaseModel, Field, StringConstraints, model_validator

from app.schemas.players import PlayerSummary

MAX_INTEGER = 2**31 - 1
TierListName = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=50)
]
TierLabel = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=30)
]
PlayerId = Annotated[int, Field(ge=1, le=MAX_INTEGER)]
MAX_TIERS = 10
MAX_TIER_LISTS_PER_USER = 20
MAX_PLAYERS = 1000


class TierRequest(BaseModel):
    label: TierLabel
    player_ids: list[PlayerId]


class Tier(BaseModel):
    id: int
    label: str
    player_ids: list[int]


class TierListWrite(BaseModel):
    name: TierListName
    tiers: Annotated[list[TierRequest], Field(max_length=MAX_TIERS)]

    @model_validator(mode="after")
    def players_are_distinct(self) -> Self:
        ids = [i for tier in self.tiers for i in tier.player_ids]
        if len(ids) > MAX_PLAYERS:
            raise ValueError("Too many players")
        if len(set(ids)) != len(ids):
            raise ValueError("A player can only appear once")
        return self


class TierList(BaseModel):
    id: int
    name: str
    tiers: list[Tier]
    share_url: str | None
    updated_at: datetime


class TierListItems(BaseModel):
    items: list[TierList]


class ShareLink(BaseModel):
    share_url: str


class SharedTier(BaseModel):
    label: str
    players: list[PlayerSummary]


class SharedTierList(BaseModel):
    name: str
    owner_username: str | None
    tiers: list[SharedTier]
