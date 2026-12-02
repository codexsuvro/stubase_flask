"""Add class sessions and class-meeting attendance.

Revision ID: a71f5c2d9e03
Revises: 4f90e3b457d2
Create Date: 2026-12-02
"""
from alembic import op
import sqlalchemy as sa


revision = "a71f5c2d9e03"
down_revision = "4f90e3b457d2"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "class_sessions",
        sa.Column("timetable_slot_id", sa.UUID(), nullable=False),
        sa.Column("offering_id", sa.UUID(), nullable=False),
        sa.Column("session_date", sa.Date(), nullable=False),
        sa.Column("start_time", sa.Time(), nullable=False),
        sa.Column("end_time", sa.Time(), nullable=False),
        sa.Column(
            "session_type",
            sa.String(length=30),
            server_default="LECTURE",
            nullable=False,
        ),
        sa.Column(
            "status",
            sa.String(length=20),
            server_default="SCHEDULED",
            nullable=False,
        ),
        sa.Column(
            "attendance_finalized",
            sa.Boolean(),
            server_default=sa.false(),
            nullable=False,
        ),
        sa.Column("created_by", sa.UUID(), nullable=False),
        sa.Column("held_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("finalized_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
        ),
        sa.CheckConstraint(
            "start_time < end_time",
            name="ck_class_session_time_range",
        ),
        sa.CheckConstraint(
            "status IN ('SCHEDULED', 'HELD', 'CANCELLED')",
            name="ck_class_session_status",
        ),
        sa.CheckConstraint(
            "(status = 'HELD' AND held_at IS NOT NULL) OR "
            "(status != 'HELD' AND held_at IS NULL)",
            name="ck_class_session_held_state",
        ),
        sa.CheckConstraint(
            "(attendance_finalized = TRUE AND finalized_at IS NOT NULL) OR "
            "(attendance_finalized = FALSE AND finalized_at IS NULL)",
            name="ck_class_session_finalized_state",
        ),
        sa.ForeignKeyConstraint(
            ["created_by"],
            ["users.id"],
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["offering_id"],
            ["course_offerings.id"],
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["timetable_slot_id"],
            ["timetable_slots.id"],
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "timetable_slot_id",
            "session_date",
            name="uq_class_session_slot_date",
        ),
    )
    op.create_index(
        "ix_class_session_offering_date_status",
        "class_sessions",
        ["offering_id", "session_date", "status"],
        unique=False,
    )

    op.create_table(
        "class_session_enrollments",
        sa.Column("class_session_id", sa.UUID(), nullable=False),
        sa.Column("enrollment_id", sa.UUID(), nullable=False),
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["class_session_id"],
            ["class_sessions.id"],
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["enrollment_id"],
            ["enrollments.id"],
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "class_session_id",
            "enrollment_id",
            name="uq_class_session_enrollment",
        ),
    )
    op.create_index(
        "ix_class_session_enrollment_enrollment",
        "class_session_enrollments",
        ["enrollment_id"],
        unique=False,
    )

    op.drop_constraint(
        "uq_attendance_enrollment_date",
        "attendances",
        type_="unique",
    )
    op.add_column(
        "attendances",
        sa.Column("class_session_id", sa.UUID(), nullable=True),
    )
    op.create_foreign_key(
        "fk_attendances_class_session_id_class_sessions",
        "attendances",
        "class_sessions",
        ["class_session_id"],
        ["id"],
        ondelete="RESTRICT",
    )
    op.create_index(
        "ix_attendances_class_session_id",
        "attendances",
        ["class_session_id"],
        unique=False,
    )
    op.create_index(
        "uq_attendance_enrollment_legacy_date",
        "attendances",
        ["enrollment_id", "attendance_date"],
        unique=True,
        postgresql_where=sa.text("class_session_id IS NULL"),
        sqlite_where=sa.text("class_session_id IS NULL"),
    )
    op.create_index(
        "uq_attendance_enrollment_class_session",
        "attendances",
        ["enrollment_id", "class_session_id"],
        unique=True,
        postgresql_where=sa.text("class_session_id IS NOT NULL"),
        sqlite_where=sa.text("class_session_id IS NOT NULL"),
    )


def downgrade():
    bind = op.get_bind()
    duplicate = bind.execute(
        sa.text(
            "SELECT enrollment_id, attendance_date "
            "FROM attendances "
            "GROUP BY enrollment_id, attendance_date "
            "HAVING count(*) > 1 "
            "LIMIT 1"
        )
    ).first()
    if duplicate is not None:
        raise RuntimeError(
            "Cannot downgrade class-session attendance while multiple "
            "attendance records exist for the same enrollment and date."
        )

    op.drop_index(
        "uq_attendance_enrollment_class_session",
        table_name="attendances",
    )
    op.drop_index(
        "uq_attendance_enrollment_legacy_date",
        table_name="attendances",
    )
    op.drop_index(
        "ix_attendances_class_session_id",
        table_name="attendances",
    )
    op.drop_constraint(
        "fk_attendances_class_session_id_class_sessions",
        "attendances",
        type_="foreignkey",
    )
    op.drop_column("attendances", "class_session_id")
    op.create_unique_constraint(
        "uq_attendance_enrollment_date",
        "attendances",
        ["enrollment_id", "attendance_date"],
    )

    op.drop_index(
        "ix_class_session_enrollment_enrollment",
        table_name="class_session_enrollments",
    )
    op.drop_table("class_session_enrollments")
    op.drop_index(
        "ix_class_session_offering_date_status",
        table_name="class_sessions",
    )
    op.drop_table("class_sessions")
