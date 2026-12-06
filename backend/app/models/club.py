from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base
from app.models.fetched import FetchedFromFpl


class Club(FetchedFromFpl, Base):
    __tablename__ = "clubs"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=False)
    code: Mapped[int]
    name: Mapped[str]
    short_name: Mapped[str]
