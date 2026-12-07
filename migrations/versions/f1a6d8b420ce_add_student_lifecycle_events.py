"""Add forward-only institutional student lifecycle events.

Revision ID: f1a6d8b420ce
Revises: e4b7c93d2a10
Create Date: 2026-12-07
"""
from alembic import op
import sqlalchemy as sa


revision = "f1a6d8b420ce"
down_revision = "e4b7c93d2a10"
branch_labels = None
depends_on = None


_STUDENT_STATUSES = (
    "'ACTIVE', 'LEAVE_OF_ABSENCE', 'WITHDRAWN', "
    "'DISMISSED', 'GRADUATED', 'TRANSFERRED'"
)


def upgrade():
    op.add_column(
        "students",
        sa.Column("institutional_status", sa.String(length=30), nullable=True),
    )
    op.create_check_constraint(
        "ck_student_institutional_status",
        "students",
        "institutional_status IS NULL OR institutional_status IN "
        f"({_STUDENT_STATUSES})",
    )
    op.create_table(
        "student_lifecycle_events",
        sa.Column("student_id", sa.UUID(), nullable=False),
        sa.Column("previous_status", sa.String(length=30), nullable=True),
        sa.Column("new_status", sa.String(length=30), nullable=False),
        sa.Column("effective_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("changed_by_user_id", sa.UUID(), nullable=False),
        sa.Column("reason", sa.String(length=500), nullable=False),
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "previous_status IS NULL OR previous_status IN "
            f"({_STUDENT_STATUSES})",
            name="ck_student_lifecycle_previous_status",
        ),
        sa.CheckConstraint(
            f"new_status IN ({_STUDENT_STATUSES})",
            name="ck_student_lifecycle_new_status",
        ),
        sa.CheckConstraint(
            "previous_status IS NULL OR previous_status != new_status",
            name="ck_student_lifecycle_transition",
        ),
        sa.ForeignKeyConstraint(
            ["changed_by_user_id"],
            ["users.id"],
            name="fk_student_lifecycle_actor",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["student_id"],
            ["students.id"],
            name="fk_student_lifecycle_student",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_student_lifecycle_student_effective",
        "student_lifecycle_events",
        ["student_id", "effective_at"],
        unique=False,
    )
    op.create_index(
        "ix_student_lifecycle_actor",
        "student_lifecycle_events",
        ["changed_by_user_id"],
        unique=False,
    )


def downgrade():
    op.drop_index(
        "ix_student_lifecycle_actor",
        table_name="student_lifecycle_events",
    )
    op.drop_index(
        "ix_student_lifecycle_student_effective",
        table_name="student_lifecycle_events",
    )
    op.drop_table("student_lifecycle_events")
    op.drop_constraint(
        "ck_student_institutional_status",
        "students",
        type_="check",
    )
    op.drop_column("students", "institutional_status")
