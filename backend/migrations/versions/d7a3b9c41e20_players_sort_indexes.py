"""players sort indexes

Revision ID: d7a3b9c41e20
Revises: 5fcdc4150add
Create Date: 2026-12-04 12:00:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "d7a3b9c41e20"
down_revision: str | Sequence[str] | None = "5fcdc4150add"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

SORT_COLUMNS = ["total_points", "form", "price"]


def upgrade() -> None:
    for column in SORT_COLUMNS:
        op.create_index(
            f"ix_players_{column}",
            "players",
            [sa.column(column).desc().nulls_last(), sa.column("id")],
        )


def downgrade() -> None:
    for column in SORT_COLUMNS:
        op.drop_index(f"ix_players_{column}", table_name="players")
