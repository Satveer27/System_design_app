"""email tokens, passwords, verification and usernames; no google sign-in

Revision ID: c5d8e1f2a4b6
Revises: a948b9ca590a
Create Date: 2026-12-02 10:00:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "c5d8e1f2a4b6"
down_revision: str | Sequence[str] | None = "a948b9ca590a"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("users", sa.Column("password_hash", sa.String(), nullable=True))
    op.add_column(
        "users",
        sa.Column(
            "email_verified", sa.Boolean(), server_default=sa.true(), nullable=False
        ),
    )
    op.alter_column("users", "email_verified", server_default=sa.false())
    op.drop_column("users", "google_account_id")
    op.create_index(
        "ix_users_username_lower",
        "users",
        [sa.text("lower(username)")],
        unique=True,
    )
    op.create_table(
        "email_tokens",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("token_hash", sa.String(), nullable=False),
        sa.Column("email", sa.String(), nullable=False),
        sa.Column("purpose", sa.String(), nullable=False),
        sa.Column("return_to", sa.String(), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("used_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("token_hash"),
    )


def downgrade() -> None:
    op.drop_table("email_tokens")
    op.drop_index("ix_users_username_lower", table_name="users")
    op.add_column("users", sa.Column("google_account_id", sa.String(), nullable=True))
    op.create_unique_constraint(
        "users_google_account_id_key", "users", ["google_account_id"]
    )
    op.drop_column("users", "email_verified")
    op.drop_column("users", "password_hash")
