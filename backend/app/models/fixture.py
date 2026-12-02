from datetime import datetime

from sqlalchemy import DateTime, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base
from app.models.fetched import FetchedFromFpl


class Fixture(FetchedFromFpl, Base):
    __tablename__ = "fixtures"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=False)
    gameweek_id: Mapped[int | None] = mapped_column(
        ForeignKey("gameweeks.id"), index=True
    )
    kickoff_time: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    home_club_id: Mapped[int] = mapped_column(ForeignKey("clubs.id"), index=True)
    away_club_id: Mapped[int] = mapped_column(ForeignKey("clubs.id"), index=True)
    home_score: Mapped[int | None]
    away_score: Mapped[int | None]
    started: Mapped[bool | None]
    finished: Mapped[bool | None]
    home_difficulty: Mapped[int]
    away_difficulty: Mapped[int]
    stats_complete: Mapped[bool] = mapped_column(default=False, server_default="false")
