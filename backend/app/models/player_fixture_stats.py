from decimal import Decimal

from sqlalchemy import ForeignKey, Numeric
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base


class PlayerFixtureStats(Base):
    """A player's stats and points in one fixture."""

    __tablename__ = "player_fixture_stats"

    player_id: Mapped[int] = mapped_column(ForeignKey("players.id"), primary_key=True)
    fixture_id: Mapped[int] = mapped_column(ForeignKey("fixtures.id"), primary_key=True)
    gameweek_id: Mapped[int] = mapped_column(ForeignKey("gameweeks.id"), index=True)
    club_id: Mapped[int] = mapped_column(ForeignKey("clubs.id"))
    opponent_id: Mapped[int] = mapped_column(ForeignKey("clubs.id"))
    was_home: Mapped[bool]
    minutes: Mapped[int]
    goals_scored: Mapped[int]
    assists: Mapped[int]
    clean_sheets: Mapped[int]
    goals_conceded: Mapped[int]
    saves: Mapped[int]
    bonus: Mapped[int]
    bps: Mapped[int]
    expected_goals: Mapped[Decimal] = mapped_column(Numeric(5, 2))
    expected_assists: Mapped[Decimal] = mapped_column(Numeric(5, 2))
    expected_goals_conceded: Mapped[Decimal] = mapped_column(Numeric(5, 2))
    defensive_contribution: Mapped[int]
    total_points: Mapped[int]
    starts: Mapped[int | None]
    threat: Mapped[Decimal | None] = mapped_column(Numeric(5, 1))
    creativity: Mapped[Decimal | None] = mapped_column(Numeric(5, 1))
    influence: Mapped[Decimal | None] = mapped_column(Numeric(5, 1))
    yellow_cards: Mapped[int | None]
    red_cards: Mapped[int | None]
