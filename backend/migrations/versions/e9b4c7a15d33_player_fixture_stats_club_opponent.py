"""player_fixture_stats club, opponent and was_home

Revision ID: e9b4c7a15d33
Revises: d7a3b9c41e20
Create Date: 2026-12-04 14:00:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "e9b4c7a15d33"
down_revision: str | Sequence[str] | None = "d7a3b9c41e20"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

TABLE = "player_fixture_stats"


def upgrade() -> None:
    op.add_column(TABLE, sa.Column("club_id", sa.Integer(), nullable=True))
    op.add_column(TABLE, sa.Column("opponent_id", sa.Integer(), nullable=True))
    op.add_column(TABLE, sa.Column("was_home", sa.Boolean(), nullable=True))
    # Rows whose player's current club played the fixture are filled from it.
    op.execute(
        """
        UPDATE player_fixture_stats AS stats
        SET club_id = players.club_id,
            opponent_id = CASE WHEN fixtures.home_club_id = players.club_id
                THEN fixtures.away_club_id ELSE fixtures.home_club_id END,
            was_home = fixtures.home_club_id = players.club_id
        FROM players, fixtures
        WHERE players.id = stats.player_id
          AND fixtures.id = stats.fixture_id
          AND players.club_id IN (fixtures.home_club_id, fixtures.away_club_id)
        """
    )
    # Any other row is deleted and its fixture is marked incomplete for the next
    # post-gameweek run to store again.
    op.execute(
        """
        UPDATE fixtures SET stats_complete = false
        WHERE id IN (SELECT fixture_id FROM player_fixture_stats WHERE club_id IS NULL)
        """
    )
    op.execute("DELETE FROM player_fixture_stats WHERE club_id IS NULL")
    for column in ("club_id", "opponent_id", "was_home"):
        op.alter_column(TABLE, column, nullable=False)
    op.create_foreign_key(None, TABLE, "clubs", ["club_id"], ["id"])
    op.create_foreign_key(None, TABLE, "clubs", ["opponent_id"], ["id"])


def downgrade() -> None:
    op.drop_column(TABLE, "was_home")
    op.drop_column(TABLE, "opponent_id")
    op.drop_column(TABLE, "club_id")
