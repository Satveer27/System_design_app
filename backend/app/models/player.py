from decimal import Decimal

from sqlalchemy import Enum, ForeignKey, Index, Numeric
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base
from app.fpl.bootstrap import Position
from app.models.fetched import FetchedFromFpl


class Player(FetchedFromFpl, Base):
    __tablename__ = "players"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=False)
    code: Mapped[int] = mapped_column(server_default="0")
    first_name: Mapped[str]
    second_name: Mapped[str]
    web_name: Mapped[str]
    club_id: Mapped[int] = mapped_column(ForeignKey("clubs.id"), index=True)
    position: Mapped[Position] = mapped_column(
        Enum(Position, native_enum=False), index=True
    )
    price: Mapped[Decimal] = mapped_column(Numeric(4, 1))  # £m
    start_price: Mapped[Decimal | None] = mapped_column(Numeric(4, 1))  # £m
    status: Mapped[str]  # FPL's status letter
    news: Mapped[str]
    chance_of_playing_next_round: Mapped[int | None]
    ownership_pct: Mapped[Decimal] = mapped_column(Numeric(4, 1))
    form: Mapped[Decimal] = mapped_column(Numeric(4, 1))
    total_points: Mapped[int]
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
    fpl_expected_points_next: Mapped[Decimal | None] = mapped_column(Numeric(4, 1))


for sort_column in (Player.total_points, Player.form, Player.price):
    Index(f"ix_players_{sort_column.key}", sort_column.desc().nulls_last(), Player.id)
