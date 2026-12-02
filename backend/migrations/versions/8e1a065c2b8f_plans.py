"""plans

Revision ID: 8e1a065c2b8f
Revises: 28a18d0f81fe
Create Date: 2026-12-02 04:06:42.651253

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "8e1a065c2b8f"
down_revision: str | Sequence[str] | None = "28a18d0f81fe"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "expected_points_snapshots", sa.Column("club_id", sa.Integer(), nullable=True)
    )
    op.add_column(
        "expected_points_snapshots",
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
            nullable=True,
        ),
    )
    op.execute(
        "UPDATE expected_points_snapshots SET club_id = players.club_id,"
        " position = players.position FROM players"
        " WHERE players.id = expected_points_snapshots.player_id"
    )
    op.alter_column("expected_points_snapshots", "club_id", nullable=False)
    op.alter_column("expected_points_snapshots", "position", nullable=False)
    op.create_foreign_key(
        "expected_points_snapshots_club_id_fkey",
        "expected_points_snapshots",
        "clubs",
        ["club_id"],
        ["id"],
    )
    op.create_table(
        "plans",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("gameweek_id", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(), nullable=False),
        sa.Column("captain_id", sa.Integer(), nullable=True),
        sa.Column("vice_captain_id", sa.Integer(), nullable=True),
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
    )
    op.create_index(op.f("ix_plans_user_id"), "plans", ["user_id"], unique=False)
    op.create_table(
        "plan_players",
        sa.Column("plan_id", sa.Integer(), nullable=False),
        sa.Column("player_id", sa.Integer(), nullable=False),
        sa.Column(
            "slot",
            sa.Enum("PITCH", "BENCH", name="slot", native_enum=False),
            nullable=False,
        ),
        sa.Column("bench_order", sa.Integer(), nullable=True),
        sa.ForeignKeyConstraint(["plan_id"], ["plans.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(
            ["player_id"],
            ["players.id"],
        ),
        sa.PrimaryKeyConstraint("plan_id", "player_id"),
    )


def downgrade() -> None:
    op.drop_constraint(
        "expected_points_snapshots_club_id_fkey",
        "expected_points_snapshots",
        type_="foreignkey",
    )
    op.drop_column("expected_points_snapshots", "position")
    op.drop_column("expected_points_snapshots", "club_id")
    op.drop_table("plan_players")
    op.drop_index(op.f("ix_plans_user_id"), table_name="plans")
    op.drop_table("plans")
