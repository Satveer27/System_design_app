from datetime import datetime
from decimal import Decimal

from sqlalchemy import DateTime, Enum, ForeignKey, Numeric
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base
from app.fpl.bootstrap import Position


class ExpectedPointsSnapshot(Base):
    """A player's expected points, price, club and position, saved before a deadline."""

    __tablename__ = "expected_points_snapshots"

    gameweek_id: Mapped[int] = mapped_column(
        ForeignKey("gameweeks.id"), primary_key=True
    )
    player_id: Mapped[int] = mapped_column(ForeignKey("players.id"), primary_key=True)
    expected_points: Mapped[Decimal | None] = mapped_column(Numeric(4, 1))
    price: Mapped[Decimal] = mapped_column(Numeric(4, 1))  # £m
    saved_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    club_id: Mapped[int] = mapped_column(ForeignKey("clubs.id"))
    position: Mapped[Position] = mapped_column(Enum(Position, native_enum=False))
