"""expected points snapshots

Revision ID: 94252e1753d6
Revises: b3f1c9d27a55
Create Date: 2026-12-01 23:03:13.043964

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "94252e1753d6"
down_revision: str | Sequence[str] | None = "b3f1c9d27a55"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "expected_points_snapshots",
        sa.Column("player_id", sa.Integer(), nullable=False),
        sa.Column("gameweek_id", sa.Integer(), nullable=False),
        sa.Column("expected_points", sa.Numeric(precision=4, scale=1), nullable=True),
        sa.Column("saved_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["gameweek_id"],
            ["gameweeks.id"],
        ),
        sa.ForeignKeyConstraint(
            ["player_id"],
            ["players.id"],
        ),
        sa.PrimaryKeyConstraint("player_id", "gameweek_id"),
    )


def downgrade() -> None:
    op.drop_table("expected_points_snapshots")
