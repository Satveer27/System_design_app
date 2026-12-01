"""users

Revision ID: 4e8e3e418a02
Revises: 79046fdd73fd
Create Date: 2026-12-01 03:09:41.826599

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "4e8e3e418a02"
down_revision: str | Sequence[str] | None = "79046fdd73fd"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "users",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("email", sa.String(), nullable=False),
        sa.Column("username", sa.String(), nullable=True),
        sa.Column("google_account_id", sa.String(), nullable=True),
        sa.Column("fpl_team_id", sa.Integer(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("email"),
        sa.UniqueConstraint("google_account_id"),
        sa.UniqueConstraint("username"),
    )


def downgrade() -> None:
    op.drop_table("users")
