from datetime import datetime

from sqlalchemy import DateTime
from sqlalchemy.orm import Mapped, mapped_column


class FetchedFromFpl:
    """Rows loaded from a raw FPL response.

    `fetched_at` is the UTC timestamp in that response's S3 key. A database trigger
    skips any update carrying an earlier one.
    """

    fetched_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
