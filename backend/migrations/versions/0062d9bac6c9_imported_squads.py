"""imported_squads

Revision ID: 0062d9bac6c9
Revises: c5d8e1f2a4b6
Create Date: 2026-12-03 21:05:11.412316

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0062d9bac6c9"
down_revision: str | Sequence[str] | None = "c5d8e1f2a4b6"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "imported_squads",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("gameweek_id", sa.Integer(), nullable=False),
        sa.Column("captain_id", sa.Integer(), nullable=False),
        sa.Column("vice_captain_id", sa.Integer(), nullable=False),
        sa.Column("bank", sa.Numeric(precision=4, scale=1), nullable=False),
        sa.Column("budget", sa.Numeric(precision=4, scale=1), nullable=False),
        sa.Column("free_transfers", sa.Integer(), nullable=False),
        sa.Column(
            "imported_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["captain_id"],
            ["players.id"],
        ),
        sa.ForeignKeyConstraint(
            ["gameweek_id"],
            ["gameweeks.id"],
        ),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(
            ["vice_captain_id"],
            ["players.id"],
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("user_id", "gameweek_id"),
    )
    op.create_table(
        "imported_squad_players",
        sa.Column("squad_id", sa.Integer(), nullable=False),
        sa.Column("player_id", sa.Integer(), nullable=False),
        sa.Column(
            "slot",
            sa.Enum("PITCH", "BENCH", name="slot", native_enum=False),
            nullable=False,
        ),
        sa.Column("bench_order", sa.Integer(), nullable=True),
        sa.ForeignKeyConstraint(
            ["player_id"],
            ["players.id"],
        ),
        sa.ForeignKeyConstraint(
            ["squad_id"], ["imported_squads.id"], ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("squad_id", "player_id"),
    )


def downgrade() -> None:
    op.drop_table("imported_squad_players")
    op.drop_table("imported_squads")
