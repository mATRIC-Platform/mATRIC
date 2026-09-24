"""add profile fields to users

Revision ID: c1a2b3d4e5f6
Revises: 6805a1bfa6f0
Create Date: 2026-09-15 10:00:00
"""
from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision = "c1a2b3d4e5f6"
down_revision = "6805a1bfa6f0"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Every column allows null so that existing accounts are untouched.
    op.add_column("users", sa.Column("first_name", sa.String(), nullable=True))
    op.add_column("users", sa.Column("last_name", sa.String(), nullable=True))
    op.add_column("users", sa.Column("phone", sa.String(), nullable=True))
    op.add_column("users", sa.Column("organisation", sa.String(), nullable=True))
    op.add_column("users", sa.Column("country", sa.String(), nullable=True))
    op.add_column("users", sa.Column("created_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column(
        "users",
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
    )


def downgrade() -> None:
    for column in ("is_active", "created_at", "country", "organisation", "phone", "last_name", "first_name"):
        op.drop_column("users", column)
