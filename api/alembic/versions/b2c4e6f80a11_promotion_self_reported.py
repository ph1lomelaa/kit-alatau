"""promotions: self_reported, edited_by

Пояс, указанный учеником при регистрации, и кто из тренеров его поправил.

Revision ID: b2c4e6f80a11
Revises: 73b1d82e9a10
"""

import sqlalchemy as sa

from alembic import op

revision = "b2c4e6f80a11"
down_revision = "73b1d82e9a10"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "promotions",
        sa.Column("self_reported", sa.Boolean(), server_default=sa.text("false"), nullable=False),
    )
    op.add_column("promotions", sa.Column("edited_by", sa.Uuid(), nullable=True))
    op.create_foreign_key(
        "fk_promotions_edited_by_users", "promotions", "users", ["edited_by"], ["id"],
        ondelete="SET NULL",
    )
    # До этой миграции регистрация помечала такой пояс только текстом заметки.
    op.execute(
        "UPDATE promotions SET self_reported = true "
        "WHERE awarded_by IS NULL AND note = 'Уровень указан учеником при регистрации'"
    )


def downgrade() -> None:
    op.drop_constraint("fk_promotions_edited_by_users", "promotions", type_="foreignkey")
    op.drop_column("promotions", "edited_by")
    op.drop_column("promotions", "self_reported")
