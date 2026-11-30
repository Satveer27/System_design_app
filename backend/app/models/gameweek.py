from datetime import datetime

from sqlalchemy import DateTime
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base


class Gameweek(Base):
    __tablename__ = "gameweeks"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=False)
    deadline_time: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    is_current: Mapped[bool]
    is_next: Mapped[bool]
    finished: Mapped[bool]
    data_checked: Mapped[bool]
