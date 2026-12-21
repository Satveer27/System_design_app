import enum
from decimal import Decimal

from sqlalchemy import Enum, ForeignKey, Numeric
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base


class ScoreSource(enum.StrEnum):
    MODEL = "model"
    FPL = "fpl"
    LAST_5 = "last_5"


class GameweekScore(Base):
    """How well one source predicted a gameweek, live or in a backtest."""

    __tablename__ = "gameweek_scores"

    season: Mapped[str] = mapped_column(primary_key=True)  # such as 2026-27
    gameweek: Mapped[int] = mapped_column(primary_key=True)
    source: Mapped[ScoreSource] = mapped_column(
        Enum(
            ScoreSource,
            native_enum=False,
            values_callable=lambda e: [m.value for m in e],
        ),
        primary_key=True,
    )
    backtest: Mapped[bool] = mapped_column(primary_key=True)
    model_version_id: Mapped[int | None] = mapped_column(
        ForeignKey("model_versions.id")
    )
    players_scored: Mapped[int]
    rmse: Mapped[Decimal] = mapped_column(Numeric(6, 3))
    mae: Mapped[Decimal] = mapped_column(Numeric(6, 3))
    team_of_the_week_points: Mapped[int]
    best_squad_points: Mapped[int]
    captain_points: Mapped[int]
