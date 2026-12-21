from datetime import datetime
from decimal import Decimal

from sqlalchemy import DateTime, Enum, ForeignKey, Numeric
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base
from app.fpl.bootstrap import Position


class Prediction(Base):
    """A player's predicted points for one gameweek, split into their parts.

    Ids are FPL's for that season; `code` identifies the player across seasons.
    """

    __tablename__ = "predictions"

    season: Mapped[str] = mapped_column(primary_key=True)  # such as 2026-27
    gameweek: Mapped[int] = mapped_column(primary_key=True)
    code: Mapped[int] = mapped_column(primary_key=True)
    player_id: Mapped[int]
    club_id: Mapped[int]
    position: Mapped[Position] = mapped_column(Enum(Position, native_enum=False))
    price: Mapped[Decimal] = mapped_column(Numeric(4, 1))  # £m
    training_run_id: Mapped[int] = mapped_column(ForeignKey("training_runs.id"))
    expected_points: Mapped[Decimal] = mapped_column(Numeric(6, 3))
    playing_points: Mapped[Decimal] = mapped_column(Numeric(6, 3))
    goals_points: Mapped[Decimal] = mapped_column(Numeric(6, 3))
    assists_points: Mapped[Decimal] = mapped_column(Numeric(6, 3))
    clean_sheet_points: Mapped[Decimal] = mapped_column(Numeric(6, 3))
    saves_points: Mapped[Decimal] = mapped_column(Numeric(6, 3))
    goals_conceded_points: Mapped[Decimal] = mapped_column(Numeric(6, 3))
    bonus_points: Mapped[Decimal] = mapped_column(Numeric(6, 3))
    defensive_contribution_points: Mapped[Decimal] = mapped_column(Numeric(6, 3))
    cards_points: Mapped[Decimal] = mapped_column(Numeric(6, 3))
    expected_goals: Mapped[Decimal] = mapped_column(Numeric(6, 3))
    expected_assists: Mapped[Decimal] = mapped_column(Numeric(6, 3))
    expected_saves: Mapped[Decimal] = mapped_column(Numeric(6, 3))
    clean_sheet_chance: Mapped[Decimal] = mapped_column(Numeric(4, 3))
    expected_to_play: Mapped[bool]
    ruled_out: Mapped[bool] = mapped_column(default=False, server_default="false")
    predicted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
