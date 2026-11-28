"""checkin_requests: «камера не работает» — отметка после подтверждения тренером

Revision ID: c3d5f7a91b22
Revises: b2c4e6f80a11
"""

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision = "c3d5f7a91b22"
down_revision = "b2c4e6f80a11"
branch_labels = None
depends_on = None

status = postgresql.ENUM("pending", "approved", "rejected", name="checkin_request_status", create_type=False)
participation = postgresql.ENUM("training", "observer", name="participation", create_type=False)


def upgrade() -> None:
    status.create(op.get_bind(), checkfirst=True)
    op.create_table(
        "checkin_requests",
        sa.Column("id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("session_id", sa.Uuid(), nullable=False),
        sa.Column("student_id", sa.Uuid(), nullable=False),
        sa.Column("status", status, nullable=False),
        sa.Column("participation", participation, nullable=False),
        sa.Column("resolved_by", sa.Uuid(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["session_id"], ["class_sessions.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["student_id"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["resolved_by"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("session_id", "student_id", name="uq_checkin_request_once"),
    )
    op.create_index("ix_checkin_requests_session_id", "checkin_requests", ["session_id"])
    op.create_index("ix_checkin_requests_student_id", "checkin_requests", ["student_id"])


def downgrade() -> None:
    op.drop_table("checkin_requests")
    status.drop(op.get_bind(), checkfirst=True)
