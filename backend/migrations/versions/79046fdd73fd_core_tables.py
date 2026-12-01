"""core tables

Revision ID: 79046fdd73fd
Revises: 600e9aa902e8
Create Date: 2026-11-30 23:02:02.368031

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "79046fdd73fd"
down_revision: str | Sequence[str] | None = "600e9aa902e8"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "clubs",
        sa.Column("id", sa.Integer(), autoincrement=False, nullable=False),
        sa.Column("name", sa.String(), nullable=False),
        sa.Column("short_name", sa.String(), nullable=False),
        sa.Column("fetched_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_table(
        "gameweeks",
        sa.Column("id", sa.Integer(), autoincrement=False, nullable=False),
        sa.Column("deadline_time", sa.DateTime(timezone=True), nullable=False),
        sa.Column("is_current", sa.Boolean(), nullable=False),
        sa.Column("is_next", sa.Boolean(), nullable=False),
        sa.Column("finished", sa.Boolean(), nullable=False),
        sa.Column("data_checked", sa.Boolean(), nullable=False),
        sa.Column("fetched_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_table(
        "fixtures",
        sa.Column("id", sa.Integer(), autoincrement=False, nullable=False),
        sa.Column("gameweek_id", sa.Integer(), nullable=True),
        sa.Column("kickoff_time", sa.DateTime(timezone=True), nullable=True),
        sa.Column("home_club_id", sa.Integer(), nullable=False),
        sa.Column("away_club_id", sa.Integer(), nullable=False),
        sa.Column("home_score", sa.Integer(), nullable=True),
        sa.Column("away_score", sa.Integer(), nullable=True),
        sa.Column("started", sa.Boolean(), nullable=False),
        sa.Column("finished", sa.Boolean(), nullable=False),
        sa.Column("home_difficulty", sa.Integer(), nullable=False),
        sa.Column("away_difficulty", sa.Integer(), nullable=False),
        sa.Column("fetched_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["away_club_id"],
            ["clubs.id"],
        ),
        sa.ForeignKeyConstraint(
            ["gameweek_id"],
            ["gameweeks.id"],
        ),
        sa.ForeignKeyConstraint(
            ["home_club_id"],
            ["clubs.id"],
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_fixtures_away_club_id"), "fixtures", ["away_club_id"], unique=False
    )
    op.create_index(
        op.f("ix_fixtures_gameweek_id"), "fixtures", ["gameweek_id"], unique=False
    )
    op.create_index(
        op.f("ix_fixtures_home_club_id"), "fixtures", ["home_club_id"], unique=False
    )
    op.create_table(
        "players",
        sa.Column("id", sa.Integer(), autoincrement=False, nullable=False),
        sa.Column("first_name", sa.String(), nullable=False),
        sa.Column("second_name", sa.String(), nullable=False),
        sa.Column("web_name", sa.String(), nullable=False),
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
        sa.Column("status", sa.String(), nullable=False),
        sa.Column("news", sa.String(), nullable=False),
        sa.Column("chance_of_playing_next_round", sa.Integer(), nullable=True),
        sa.Column("ownership_pct", sa.Numeric(precision=4, scale=1), nullable=False),
        sa.Column("form", sa.Numeric(precision=4, scale=1), nullable=False),
        sa.Column("total_points", sa.Integer(), nullable=False),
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
            "fpl_expected_points_next", sa.Numeric(precision=4, scale=1), nullable=True
        ),
        sa.Column("fetched_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["club_id"],
            ["clubs.id"],
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_players_club_id"), "players", ["club_id"], unique=False)
    op.create_index(op.f("ix_players_position"), "players", ["position"], unique=False)
    create_older_data_triggers()


def create_older_data_triggers() -> None:
    """Updates with an earlier `fetched_at` than the stored row change nothing."""
    op.execute(
        """
        CREATE FUNCTION skip_older_data() RETURNS trigger LANGUAGE plpgsql
        AS $$ BEGIN RETURN NULL; END $$
        """
    )
    op.execute(
        """
        CREATE TRIGGER skip_older_data BEFORE UPDATE ON clubs
        FOR EACH ROW WHEN (NEW.fetched_at < OLD.fetched_at)
        EXECUTE FUNCTION skip_older_data()
        """
    )
    op.execute(
        """
        CREATE TRIGGER skip_older_data BEFORE UPDATE ON gameweeks
        FOR EACH ROW WHEN (NEW.fetched_at < OLD.fetched_at)
        EXECUTE FUNCTION skip_older_data()
        """
    )
    op.execute(
        """
        CREATE TRIGGER skip_older_data BEFORE UPDATE ON players
        FOR EACH ROW WHEN (NEW.fetched_at < OLD.fetched_at)
        EXECUTE FUNCTION skip_older_data()
        """
    )
    op.execute(
        """
        CREATE TRIGGER skip_older_data BEFORE UPDATE ON fixtures
        FOR EACH ROW WHEN (NEW.fetched_at < OLD.fetched_at)
        EXECUTE FUNCTION skip_older_data()
        """
    )


def downgrade() -> None:
    op.drop_index(op.f("ix_players_position"), table_name="players")
    op.drop_index(op.f("ix_players_club_id"), table_name="players")
    op.drop_table("players")
    op.drop_index(op.f("ix_fixtures_home_club_id"), table_name="fixtures")
    op.drop_index(op.f("ix_fixtures_gameweek_id"), table_name="fixtures")
    op.drop_index(op.f("ix_fixtures_away_club_id"), table_name="fixtures")
    op.drop_table("fixtures")
    op.drop_table("gameweeks")
    op.drop_table("clubs")
    op.execute("DROP FUNCTION skip_older_data()")
