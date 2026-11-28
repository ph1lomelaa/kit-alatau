"""Add stable Google identity to users.

Revision ID: 73b1d82e9a10
Revises: 4e8e7ca49130
"""
from alembic import op
import sqlalchemy as sa

revision = "73b1d82e9a10"
down_revision = "4e8e7ca49130"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("users", sa.Column("google_sub", sa.String(255), nullable=True))
    op.create_unique_constraint("uq_users_google_sub", "users", ["google_sub"])


def downgrade():
    op.drop_constraint("uq_users_google_sub", "users", type_="unique")
    op.drop_column("users", "google_sub")
