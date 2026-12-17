"""Add analytics and reporting query indexes.

Revision ID: 3f6ac18d8b9a
Revises: f1a6d8b420ce
Create Date: 2026-12-17
"""

from alembic import op


revision = "3f6ac18d8b9a"
down_revision = "f1a6d8b420ce"
branch_labels = None
depends_on = None


def upgrade():
    op.create_index(
        "ix_course_offering_semester_status",
        "course_offerings",
        ["semester_id", "status"],
        unique=False,
    )
    op.create_index(
        "ix_enrollment_offering_status",
        "enrollments",
        ["offering_id", "status"],
        unique=False,
    )
    op.create_index(
        "ix_course_grade_publication_result",
        "course_grades",
        ["publication_status", "result_status"],
        unique=False,
    )
    op.create_index(
        "ix_assignment_offering_status_due",
        "assignments",
        ["offering_id", "status", "due_at"],
        unique=False,
    )
    op.create_index(
        "ix_assessment_roster_assessment_finalized",
        "assessment_participation_rosters",
        ["assessment_id", "finalized_at"],
        unique=False,
    )
    op.create_index(
        "ix_student_institutional_status",
        "students",
        ["institutional_status"],
        unique=False,
    )
    op.create_index(
        "ix_class_session_offering_status_finalized",
        "class_sessions",
        ["offering_id", "status", "attendance_finalized"],
        unique=False,
    )


def downgrade():
    op.drop_index(
        "ix_class_session_offering_status_finalized",
        table_name="class_sessions",
    )
    op.drop_index(
        "ix_student_institutional_status",
        table_name="students",
    )
    op.drop_index(
        "ix_assessment_roster_assessment_finalized",
        table_name="assessment_participation_rosters",
    )
    op.drop_index(
        "ix_assignment_offering_status_due",
        table_name="assignments",
    )
    op.drop_index(
        "ix_course_grade_publication_result",
        table_name="course_grades",
    )
    op.drop_index(
        "ix_enrollment_offering_status",
        table_name="enrollments",
    )
    op.drop_index(
        "ix_course_offering_semester_status",
        table_name="course_offerings",
    )
