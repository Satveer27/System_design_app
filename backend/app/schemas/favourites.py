from datetime import datetime

from pydantic import BaseModel

from app.schemas.players import ClubSummary, PlayerSummary


class Favourites(BaseModel):
    players: list[PlayerSummary]
    clubs: list[ClubSummary]
    data_updated_at: datetime | None
