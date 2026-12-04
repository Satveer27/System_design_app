"""favourites

Revision ID: 5fcdc4150add
Revises: 0062d9bac6c9
Create Date: 2026-12-04 03:53:09.081133

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "5fcdc4150add"
down_revision: str | Sequence[str] | None = "0062d9bac6c9"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "favourite_clubs",
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("club_id", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(
            ["club_id"],
            ["clubs.id"],
        ),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("user_id", "club_id"),
    )
    op.create_table(
        "favourite_players",
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("player_id", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(
            ["player_id"],
            ["players.id"],
        ),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("user_id", "player_id"),
    )


def downgrade() -> None:
    op.drop_table("favourite_players")
    op.drop_table("favourite_clubs")
