"""initial

Revision ID: 600e9aa902e8
Revises:
Create Date: 2026-11-28 21:00:17.227310

"""

from collections.abc import Sequence

revision: str = "600e9aa902e8"
down_revision: str | Sequence[str] | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    pass


def downgrade() -> None:
    pass
