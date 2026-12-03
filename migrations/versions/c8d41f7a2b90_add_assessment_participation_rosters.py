"""Add explicit assessment participation rosters.

Revision ID: c8d41f7a2b90
Revises: a71f5c2d9e03
Create Date: 2026-12-03
"""
from alembic import op
import sqlalchemy as sa


revision = "c8d41f7a2b90"
down_revision = "a71f5c2d9e03"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "assessment_participation_rosters",
        sa.Column("assessment_id", sa.UUID(), nullable=False),
        sa.Column("captured_by", sa.UUID(), nullable=False),
        sa.Column("finalized_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("finalized_by", sa.UUID(), nullable=True),
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "(finalized_at IS NULL AND finalized_by IS NULL) OR "
            "(finalized_at IS NOT NULL AND finalized_by IS NOT NULL)",
            name="ck_assessment_roster_finalized_state",
        ),
        sa.ForeignKeyConstraint(
            ["assessment_id"],
            ["assessments.id"],
            name="fk_assessment_participation_rosters_assessment_id_assessments",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["captured_by"],
            ["users.id"],
            name="fk_assessment_participation_rosters_captured_by_users",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["finalized_by"],
            ["users.id"],
            name="fk_assessment_participation_rosters_finalized_by_users",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "assessment_id",
            name="uq_assessment_participation_roster_assessment",
        ),
    )

    op.create_table(
        "assessment_participations",
        sa.Column("roster_id", sa.UUID(), nullable=False),
        sa.Column("enrollment_id", sa.UUID(), nullable=False),
        sa.Column(
            "status",
            sa.String(length=20),
            server_default="PENDING",
            nullable=False,
        ),
        sa.Column("marked_by", sa.UUID(), nullable=True),
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "status IN ('PENDING', 'ATTENDED', 'ABSENT', 'EXCUSED')",
            name="ck_assessment_participation_status",
        ),
        sa.CheckConstraint(
            "(status = 'PENDING' AND marked_by IS NULL) OR "
            "(status != 'PENDING' AND marked_by IS NOT NULL)",
            name="ck_assessment_participation_marker",
        ),
        sa.ForeignKeyConstraint(
            ["enrollment_id"],
            ["enrollments.id"],
            name="fk_assessment_participations_enrollment_id_enrollments",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["marked_by"],
            ["users.id"],
            name="fk_assessment_participations_marked_by_users",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["roster_id"],
            ["assessment_participation_rosters.id"],
            name="fk_assessment_participations_roster",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "roster_id",
            "enrollment_id",
            name="uq_assessment_participation_roster_enrollment",
        ),
    )
    op.create_index(
        "ix_assessment_participations_enrollment_id",
        "assessment_participations",
        ["enrollment_id"],
        unique=False,
    )


def downgrade():
    op.drop_index(
        "ix_assessment_participations_enrollment_id",
        table_name="assessment_participations",
    )
    op.drop_table("assessment_participations")
    op.drop_table("assessment_participation_rosters")
