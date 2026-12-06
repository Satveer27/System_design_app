"""player and club codes for Premier League images

Revision ID: a1d5e7c03b92
Revises: f2c6a8d91b47
Create Date: 2026-12-06 12:00:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "a1d5e7c03b92"
down_revision: str | Sequence[str] | None = "f2c6a8d91b47"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

TABLES = ("clubs", "players")


def upgrade() -> None:
    for table in TABLES:
        op.add_column(
            table,
            sa.Column("code", sa.Integer(), nullable=False, server_default="0"),
        )
        op.alter_column(table, "code", server_default=None)


def downgrade() -> None:
    for table in TABLES:
        op.drop_column(table, "code")
