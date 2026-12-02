"""player fixture stats and fpl request pause

Revision ID: 28a18d0f81fe
Revises: 94252e1753d6
Create Date: 2026-12-02 01:16:43.155271

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "28a18d0f81fe"
down_revision: str | Sequence[str] | None = "94252e1753d6"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "fpl_request_pause",
        sa.Column("id", sa.Integer(), autoincrement=False, nullable=False),
        sa.Column("paused_until", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_table(
        "player_fixture_stats",
        sa.Column("player_id", sa.Integer(), nullable=False),
        sa.Column("fixture_id", sa.Integer(), nullable=False),
        sa.Column("gameweek_id", sa.Integer(), nullable=False),
        sa.Column("minutes", sa.Integer(), nullable=False),
        sa.Column("goals_scored", sa.Integer(), nullable=False),
        sa.Column("assists", sa.Integer(), nullable=False),
        sa.Column("clean_sheets", sa.Integer(), nullable=False),
        sa.Column("goals_conceded", sa.Integer(), nullable=False),
        sa.Column("saves", sa.Integer(), nullable=False),
        sa.Column("bonus", sa.Integer(), nullable=False),
        sa.Column("bps", sa.Integer(), nullable=False),
        sa.Column("expected_goals", sa.Numeric(precision=5, scale=2), nullable=False),
        sa.Column("expected_assists", sa.Numeric(precision=5, scale=2), nullable=False),
        sa.Column(
            "expected_goals_conceded", sa.Numeric(precision=5, scale=2), nullable=False
        ),
        sa.Column("defensive_contribution", sa.Integer(), nullable=False),
        sa.Column("total_points", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(
            ["fixture_id"],
            ["fixtures.id"],
        ),
        sa.ForeignKeyConstraint(
            ["gameweek_id"],
            ["gameweeks.id"],
        ),
        sa.ForeignKeyConstraint(
            ["player_id"],
            ["players.id"],
        ),
        sa.PrimaryKeyConstraint("player_id", "fixture_id"),
    )
    op.create_index(
        op.f("ix_player_fixture_stats_gameweek_id"),
        "player_fixture_stats",
        ["gameweek_id"],
        unique=False,
    )
    op.add_column(
        "fixtures",
        sa.Column(
            "stats_complete", sa.Boolean(), server_default="false", nullable=False
        ),
    )


def downgrade() -> None:
    op.drop_table("fpl_request_pause")
    op.drop_column("fixtures", "stats_complete")
    op.drop_index(
        op.f("ix_player_fixture_stats_gameweek_id"), table_name="player_fixture_stats"
    )
    op.drop_table("player_fixture_stats")
