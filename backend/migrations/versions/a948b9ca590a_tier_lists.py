"""tier_lists

Revision ID: a948b9ca590a
Revises: 8e1a065c2b8f
Create Date: 2026-12-02 07:19:34.772908

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "a948b9ca590a"
down_revision: str | Sequence[str] | None = "8e1a065c2b8f"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "tier_lists",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(), nullable=False),
        sa.Column("share_token", sa.String(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("share_token"),
    )
    op.create_index(
        op.f("ix_tier_lists_user_id"), "tier_lists", ["user_id"], unique=False
    )
    op.create_table(
        "tiers",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("tier_list_id", sa.Integer(), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("label", sa.String(), nullable=False),
        sa.ForeignKeyConstraint(
            ["tier_list_id"], ["tier_lists.id"], ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_tiers_tier_list_id"), "tiers", ["tier_list_id"], unique=False
    )
    op.create_table(
        "tier_players",
        sa.Column("tier_id", sa.Integer(), nullable=False),
        sa.Column("player_id", sa.Integer(), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(
            ["player_id"],
            ["players.id"],
        ),
        sa.ForeignKeyConstraint(["tier_id"], ["tiers.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("tier_id", "player_id"),
    )


def downgrade() -> None:
    op.drop_table("tier_players")
    op.drop_index(op.f("ix_tiers_tier_list_id"), table_name="tiers")
    op.drop_table("tiers")
    op.drop_index(op.f("ix_tier_lists_user_id"), table_name="tier_lists")
    op.drop_table("tier_lists")
