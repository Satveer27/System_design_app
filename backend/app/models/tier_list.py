from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base


class TierList(Base):
    __tablename__ = "tier_lists"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    name: Mapped[str]
    share_token: Mapped[str | None] = mapped_column(unique=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )
    tiers: Mapped[list["Tier"]] = relationship(
        cascade="all, delete-orphan", lazy="selectin", order_by="Tier.position"
    )


class Tier(Base):
    __tablename__ = "tiers"

    id: Mapped[int] = mapped_column(primary_key=True)
    tier_list_id: Mapped[int] = mapped_column(
        ForeignKey("tier_lists.id", ondelete="CASCADE"), index=True
    )
    position: Mapped[int]
    label: Mapped[str]
    players: Mapped[list["TierPlayer"]] = relationship(
        cascade="all, delete-orphan", lazy="selectin", order_by="TierPlayer.position"
    )


class TierPlayer(Base):
    __tablename__ = "tier_players"

    tier_id: Mapped[int] = mapped_column(
        ForeignKey("tiers.id", ondelete="CASCADE"), primary_key=True
    )
    player_id: Mapped[int] = mapped_column(ForeignKey("players.id"), primary_key=True)
    position: Mapped[int]
