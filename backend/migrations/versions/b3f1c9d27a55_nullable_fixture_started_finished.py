"""nullable fixture started and finished

Revision ID: b3f1c9d27a55
Revises: 4e8e3e418a02
Create Date: 2026-12-01 20:30:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "b3f1c9d27a55"
down_revision: str | Sequence[str] | None = "4e8e3e418a02"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.alter_column("fixtures", "started", existing_type=sa.Boolean(), nullable=True)
    op.alter_column("fixtures", "finished", existing_type=sa.Boolean(), nullable=True)


def downgrade() -> None:
    op.execute("UPDATE fixtures SET started = false WHERE started IS NULL")
    op.execute("UPDATE fixtures SET finished = false WHERE finished IS NULL")
    op.alter_column("fixtures", "finished", existing_type=sa.Boolean(), nullable=False)
    op.alter_column("fixtures", "started", existing_type=sa.Boolean(), nullable=False)
