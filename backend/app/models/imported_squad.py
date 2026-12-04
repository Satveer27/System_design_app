from datetime import datetime
from decimal import Decimal

from sqlalchemy import DateTime, Enum, ForeignKey, Numeric, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base
from app.rules.squad import Slot


class ImportedSquad(Base):
    __tablename__ = "imported_squads"
    __table_args__ = (UniqueConstraint("user_id", "gameweek_id"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    gameweek_id: Mapped[int] = mapped_column(ForeignKey("gameweeks.id"))
    source_gameweek: Mapped[int] = mapped_column(ForeignKey("gameweeks.id"))
    deadline_gameweek: Mapped[int] = mapped_column(ForeignKey("gameweeks.id"))
    captain_id: Mapped[int] = mapped_column(ForeignKey("players.id"))
    vice_captain_id: Mapped[int] = mapped_column(ForeignKey("players.id"))
    bank: Mapped[Decimal] = mapped_column(Numeric(4, 1))  # £m
    free_transfers: Mapped[int]
    imported_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    players: Mapped[list["ImportedSquadPlayer"]] = relationship(
        cascade="all, delete-orphan",
        lazy="selectin",
        order_by="ImportedSquadPlayer.player_id",
    )


class ImportedSquadPlayer(Base):
    __tablename__ = "imported_squad_players"

    squad_id: Mapped[int] = mapped_column(
        ForeignKey("imported_squads.id", ondelete="CASCADE"), primary_key=True
    )
    player_id: Mapped[int] = mapped_column(ForeignKey("players.id"), primary_key=True)
    slot: Mapped[Slot] = mapped_column(Enum(Slot, native_enum=False))
    bench_order: Mapped[int | None]
    purchase_price: Mapped[Decimal | None] = mapped_column(Numeric(4, 1))  # £m
