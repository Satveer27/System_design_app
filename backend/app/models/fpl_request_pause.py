from datetime import datetime

from sqlalchemy import DateTime
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base


class FplRequestPause(Base):
    """The one row that says FPL requests wait until `paused_until`, set after a 429."""

    __tablename__ = "fpl_request_pause"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=False)
    paused_until: Mapped[datetime] = mapped_column(DateTime(timezone=True))
