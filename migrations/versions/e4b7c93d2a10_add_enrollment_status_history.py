"""Add auditable enrollment status history.

Revision ID: e4b7c93d2a10
Revises: d3ab9c5e17f0
Create Date: 2026-12-03
"""
from alembic import op
import sqlalchemy as sa


revision = "e4b7c93d2a10"
down_revision = "d3ab9c5e17f0"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "enrollment_status_history",
        sa.Column("enrollment_id", sa.UUID(), nullable=False),
        sa.Column("previous_status", sa.String(length=20), nullable=True),
        sa.Column("new_status", sa.String(length=20), nullable=False),
        sa.Column("effective_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("changed_by_user_id", sa.UUID(), nullable=False),
        sa.Column("reason", sa.String(length=500), nullable=False),
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "previous_status IS NULL OR "
            "previous_status IN ('ENROLLED', 'WITHDRAWN', 'COMPLETED')",
            name="ck_enrollment_history_previous_status",
        ),
        sa.CheckConstraint(
            "new_status IN ('ENROLLED', 'WITHDRAWN', 'COMPLETED')",
            name="ck_enrollment_history_new_status",
        ),
        sa.CheckConstraint(
            "(previous_status IS NULL AND new_status = 'ENROLLED') OR "
            "(previous_status IS NOT NULL AND previous_status != new_status)",
            name="ck_enrollment_history_transition",
        ),
        sa.ForeignKeyConstraint(
            ["changed_by_user_id"],
            ["users.id"],
            name="fk_enrollment_status_history_actor",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["enrollment_id"],
            ["enrollments.id"],
            name="fk_enrollment_status_history_enrollment",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_enrollment_status_history_enrollment_effective",
        "enrollment_status_history",
        ["enrollment_id", "effective_at"],
        unique=False,
    )
    op.create_index(
        "ix_enrollment_status_history_actor",
        "enrollment_status_history",
        ["changed_by_user_id"],
        unique=False,
    )


def downgrade():
    op.drop_index(
        "ix_enrollment_status_history_actor",
        table_name="enrollment_status_history",
    )
    op.drop_index(
        "ix_enrollment_status_history_enrollment_effective",
        table_name="enrollment_status_history",
    )
    op.drop_table("enrollment_status_history")
