from datetime import datetime

from sqlalchemy import DateTime, Enum, ForeignKey, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base
from app.rules.squad import Slot
from app.rules.transfers import Chip


class Plan(Base):
    __tablename__ = "plans"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    gameweek_id: Mapped[int] = mapped_column(ForeignKey("gameweeks.id"))
    name: Mapped[str]
    captain_id: Mapped[int | None] = mapped_column(ForeignKey("players.id"))
    vice_captain_id: Mapped[int | None] = mapped_column(ForeignKey("players.id"))
    chip: Mapped[Chip | None] = mapped_column(Enum(Chip, native_enum=False))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )
    players: Mapped[list["PlanPlayer"]] = relationship(
        cascade="all, delete-orphan", lazy="selectin", order_by="PlanPlayer.player_id"
    )


class PlanPlayer(Base):
    __tablename__ = "plan_players"

    plan_id: Mapped[int] = mapped_column(
        ForeignKey("plans.id", ondelete="CASCADE"), primary_key=True
    )
    player_id: Mapped[int] = mapped_column(ForeignKey("players.id"), primary_key=True)
    slot: Mapped[Slot] = mapped_column(Enum(Slot, native_enum=False))
    bench_order: Mapped[int | None]
