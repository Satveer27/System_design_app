import enum

from sqlalchemy import Enum
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base


class TeamKind(enum.StrEnum):
    TEAM_OF_THE_WEEK = "team_of_the_week"
    BEST_SQUAD = "best_squad"


class PredictedTeam(Base):
    """A player in a predicted team for one gameweek."""

    __tablename__ = "predicted_teams"

    season: Mapped[str] = mapped_column(primary_key=True)  # such as 2026-27
    gameweek: Mapped[int] = mapped_column(primary_key=True)
    team: Mapped[TeamKind] = mapped_column(
        Enum(
            TeamKind, native_enum=False, values_callable=lambda e: [m.value for m in e]
        ),
        primary_key=True,
    )
    code: Mapped[int] = mapped_column(primary_key=True)
    starts: Mapped[bool]
    is_captain: Mapped[bool]
