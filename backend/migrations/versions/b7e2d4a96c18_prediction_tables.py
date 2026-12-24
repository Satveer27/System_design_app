"""prediction tables

Revision ID: b7e2d4a96c18
Revises: a1d5e7c03b92
Create Date: 2026-12-21 21:44:49.356101

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "b7e2d4a96c18"
down_revision: str | Sequence[str] | None = "a1d5e7c03b92"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "model_versions",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(), nullable=False),
        sa.Column("summary", sa.String(), nullable=False),
        sa.Column("released_on", sa.Date(), nullable=False),
        sa.Column("results", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("name"),
    )
    op.create_table(
        "predicted_teams",
        sa.Column("season", sa.String(), nullable=False),
        sa.Column("gameweek", sa.Integer(), nullable=False),
        sa.Column(
            "team",
            sa.Enum(
                "team_of_the_week", "best_squad", name="teamkind", native_enum=False
            ),
            nullable=False,
        ),
        sa.Column("code", sa.Integer(), nullable=False),
        sa.Column("starts", sa.Boolean(), nullable=False),
        sa.Column("is_captain", sa.Boolean(), nullable=False),
        sa.PrimaryKeyConstraint("season", "gameweek", "team", "code"),
    )
    op.create_table(
        "gameweek_scores",
        sa.Column("season", sa.String(), nullable=False),
        sa.Column("gameweek", sa.Integer(), nullable=False),
        sa.Column(
            "source",
            sa.Enum("model", "fpl", "last_5", name="scoresource", native_enum=False),
            nullable=False,
        ),
        sa.Column("backtest", sa.Boolean(), nullable=False),
        sa.Column("model_version_id", sa.Integer(), nullable=True),
        sa.Column("players_scored", sa.Integer(), nullable=False),
        sa.Column("rmse", sa.Numeric(precision=9, scale=6), nullable=False),
        sa.Column("mae", sa.Numeric(precision=9, scale=6), nullable=False),
        sa.Column("team_of_the_week_points", sa.Integer(), nullable=False),
        sa.Column("best_squad_points", sa.Integer(), nullable=False),
        sa.Column("captain_points", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(
            ["model_version_id"],
            ["model_versions.id"],
        ),
        sa.PrimaryKeyConstraint("season", "gameweek", "source", "backtest"),
    )
    op.create_table(
        "training_runs",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("model_version_id", sa.Integer(), nullable=False),
        sa.Column("season", sa.String(), nullable=False),
        sa.Column("last_gameweek", sa.Integer(), nullable=False),
        sa.Column("row_count", sa.Integer(), nullable=False),
        sa.Column("model_s3_key", sa.String(), nullable=False),
        sa.Column("mlflow_run_id", sa.String(), nullable=True),
        sa.Column("trained_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["model_version_id"],
            ["model_versions.id"],
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_table(
        "predictions",
        sa.Column("season", sa.String(), nullable=False),
        sa.Column("gameweek", sa.Integer(), nullable=False),
        sa.Column("code", sa.Integer(), nullable=False),
        sa.Column("player_id", sa.Integer(), nullable=False),
        sa.Column("club_id", sa.Integer(), nullable=False),
        sa.Column(
            "position",
            sa.Enum(
                "GOALKEEPER",
                "DEFENDER",
                "MIDFIELDER",
                "FORWARD",
                name="position",
                native_enum=False,
            ),
            nullable=False,
        ),
        sa.Column("price", sa.Numeric(precision=4, scale=1), nullable=False),
        sa.Column("training_run_id", sa.Integer(), nullable=False),
        sa.Column("expected_points", sa.Numeric(precision=6, scale=3), nullable=False),
        sa.Column("playing_points", sa.Numeric(precision=6, scale=3), nullable=False),
        sa.Column("goals_points", sa.Numeric(precision=6, scale=3), nullable=False),
        sa.Column("assists_points", sa.Numeric(precision=6, scale=3), nullable=False),
        sa.Column(
            "clean_sheet_points", sa.Numeric(precision=6, scale=3), nullable=False
        ),
        sa.Column("saves_points", sa.Numeric(precision=6, scale=3), nullable=False),
        sa.Column(
            "goals_conceded_points", sa.Numeric(precision=6, scale=3), nullable=False
        ),
        sa.Column("bonus_points", sa.Numeric(precision=6, scale=3), nullable=False),
        sa.Column(
            "defensive_contribution_points",
            sa.Numeric(precision=6, scale=3),
            nullable=False,
        ),
        sa.Column("cards_points", sa.Numeric(precision=6, scale=3), nullable=False),
        sa.Column("expected_goals", sa.Numeric(precision=6, scale=3), nullable=False),
        sa.Column("expected_assists", sa.Numeric(precision=6, scale=3), nullable=False),
        sa.Column("expected_saves", sa.Numeric(precision=6, scale=3), nullable=False),
        sa.Column(
            "clean_sheet_chance", sa.Numeric(precision=4, scale=3), nullable=False
        ),
        sa.Column("expected_to_play", sa.Boolean(), nullable=False),
        sa.Column("ruled_out", sa.Boolean(), server_default="false", nullable=False),
        sa.Column("predicted_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["training_run_id"],
            ["training_runs.id"],
        ),
        sa.PrimaryKeyConstraint("season", "gameweek", "code"),
    )
    op.add_column(
        "player_fixture_stats", sa.Column("starts", sa.Integer(), nullable=True)
    )
    op.add_column(
        "player_fixture_stats",
        sa.Column("threat", sa.Numeric(precision=5, scale=1), nullable=True),
    )
    op.add_column(
        "player_fixture_stats",
        sa.Column("creativity", sa.Numeric(precision=5, scale=1), nullable=True),
    )
    op.add_column(
        "player_fixture_stats",
        sa.Column("influence", sa.Numeric(precision=5, scale=1), nullable=True),
    )
    op.add_column(
        "player_fixture_stats", sa.Column("yellow_cards", sa.Integer(), nullable=True)
    )
    op.add_column(
        "player_fixture_stats", sa.Column("red_cards", sa.Integer(), nullable=True)
    )


def downgrade() -> None:
    op.drop_column("player_fixture_stats", "red_cards")
    op.drop_column("player_fixture_stats", "yellow_cards")
    op.drop_column("player_fixture_stats", "influence")
    op.drop_column("player_fixture_stats", "creativity")
    op.drop_column("player_fixture_stats", "threat")
    op.drop_column("player_fixture_stats", "starts")
    op.drop_table("predictions")
    op.drop_table("training_runs")
    op.drop_table("gameweek_scores")
    op.drop_table("predicted_teams")
    op.drop_table("model_versions")
