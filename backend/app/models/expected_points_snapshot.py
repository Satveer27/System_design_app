from datetime import datetime
from decimal import Decimal

from sqlalchemy import DateTime, ForeignKey, Numeric
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base


class ExpectedPointsSnapshot(Base):
    """FPL's expected points and the price of a player, saved before a deadline."""

    __tablename__ = "expected_points_snapshots"

    gameweek_id: Mapped[int] = mapped_column(
        ForeignKey("gameweeks.id"), primary_key=True
    )
    player_id: Mapped[int] = mapped_column(ForeignKey("players.id"), primary_key=True)
    expected_points: Mapped[Decimal | None] = mapped_column(Numeric(4, 1))
    price: Mapped[Decimal] = mapped_column(Numeric(4, 1))  # £m
    saved_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
