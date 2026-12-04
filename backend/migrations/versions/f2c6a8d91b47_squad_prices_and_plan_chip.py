"""squad purchase prices and gameweeks, player start price and plan chip

Revision ID: f2c6a8d91b47
Revises: e9b4c7a15d33
Create Date: 2026-12-04 18:00:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "f2c6a8d91b47"
down_revision: str | Sequence[str] | None = "e9b4c7a15d33"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

PRICE = sa.Numeric(precision=4, scale=1)


def upgrade() -> None:
    op.add_column("players", sa.Column("start_price", PRICE, nullable=True))
    op.add_column(
        "plans",
        sa.Column(
            "chip",
            sa.Enum("WILDCARD", "FREE_HIT", name="chip", native_enum=False),
            nullable=True,
        ),
    )
    # Deletes every stored squad; its players go with it.
    op.execute("DELETE FROM imported_squads")
    for column in ("source_gameweek", "deadline_gameweek"):
        op.add_column(
            "imported_squads", sa.Column(column, sa.Integer(), nullable=False)
        )
        op.create_foreign_key(None, "imported_squads", "gameweeks", [column], ["id"])
    op.add_column(
        "imported_squad_players", sa.Column("purchase_price", PRICE, nullable=True)
    )


def downgrade() -> None:
    op.drop_column("imported_squad_players", "purchase_price")
    op.drop_column("imported_squads", "deadline_gameweek")
    op.drop_column("imported_squads", "source_gameweek")
    op.drop_column("plans", "chip")
    op.drop_column("players", "start_price")
