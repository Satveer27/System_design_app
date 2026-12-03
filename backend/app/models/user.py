from datetime import datetime

from sqlalchemy import DateTime, false, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(unique=True)
    username: Mapped[str | None] = mapped_column(unique=True)
    google_account_id: Mapped[str | None] = mapped_column(unique=True)
    password_hash: Mapped[str | None]
    email_verified: Mapped[bool] = mapped_column(default=False, server_default=false())
    fpl_team_id: Mapped[int | None]
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    @property
    def has_password(self) -> bool:
        return self.password_hash is not None
