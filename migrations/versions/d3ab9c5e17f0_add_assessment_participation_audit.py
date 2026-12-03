"""Audit assessment participation status changes.

Revision ID: d3ab9c5e17f0
Revises: c8d41f7a2b90
Create Date: 2026-12-03
"""
from alembic import op
import sqlalchemy as sa


revision = "d3ab9c5e17f0"
down_revision = "c8d41f7a2b90"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "assessment_participation_audits",
        sa.Column("participation_id", sa.UUID(), nullable=False),
        sa.Column("changed_by_user_id", sa.UUID(), nullable=False),
        sa.Column("previous_status", sa.String(length=20), nullable=False),
        sa.Column("new_status", sa.String(length=20), nullable=False),
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["changed_by_user_id"],
            ["users.id"],
            name="fk_assessment_participation_audits_user",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["participation_id"],
            ["assessment_participations.id"],
            name="fk_assessment_participation_audits_entry",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_assessment_participation_audits_participation",
        "assessment_participation_audits",
        ["participation_id"],
        unique=False,
    )
    op.create_index(
        "ix_assessment_participation_audits_actor",
        "assessment_participation_audits",
        ["changed_by_user_id"],
        unique=False,
    )


def downgrade():
    op.drop_index(
        "ix_assessment_participation_audits_actor",
        table_name="assessment_participation_audits",
    )
    op.drop_index(
        "ix_assessment_participation_audits_participation",
        table_name="assessment_participation_audits",
    )
    op.drop_table("assessment_participation_audits")
