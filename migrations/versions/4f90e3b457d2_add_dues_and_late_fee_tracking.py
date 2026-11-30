"""add dues and late fee tracking

Revision ID: 4f90e3b457d2
Revises: f75aa9626417
Create Date: 2026-11-30 10:00:00.000000

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = '4f90e3b457d2'
down_revision = 'f75aa9626417'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table('late_fee_policies',
        sa.Column('department_id', sa.UUID(), nullable=False),
        sa.Column('academic_year_id', sa.UUID(), nullable=False),
        sa.Column('semester_id', sa.UUID(), nullable=False),
        sa.Column('grace_days', sa.Integer(), nullable=False),
        sa.Column('late_fee_type', sa.String(length=20), nullable=False),
        sa.Column('flat_amount', sa.Numeric(precision=12, scale=2), nullable=True),
        sa.Column('percent', sa.Numeric(precision=12, scale=4), nullable=True),
        sa.Column('max_late_fee', sa.Numeric(precision=12, scale=2), nullable=True),
        sa.Column('status', sa.String(length=20), nullable=False),
        sa.Column('activated_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('archived_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('id', sa.UUID(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint('grace_days >= 0', name='ck_late_fee_policy_grace_days'),
        sa.CheckConstraint("late_fee_type IN ('FLAT', 'PERCENT')", name='ck_late_fee_policy_type'),
        sa.CheckConstraint('flat_amount > 0', name='ck_late_fee_policy_flat_amount'),
        sa.CheckConstraint('percent > 0 AND percent <= 100', name='ck_late_fee_policy_percent'),
        sa.CheckConstraint('max_late_fee > 0', name='ck_late_fee_policy_max'),
        sa.CheckConstraint("(late_fee_type = 'FLAT' AND flat_amount IS NOT NULL AND percent IS NULL) OR (late_fee_type = 'PERCENT' AND percent IS NOT NULL AND flat_amount IS NULL)", name='ck_late_fee_policy_amount_source'),
        sa.CheckConstraint("status IN ('DRAFT', 'ACTIVE', 'ARCHIVED')", name='ck_late_fee_policy_status'),
        sa.CheckConstraint("(status = 'ACTIVE' AND activated_at IS NOT NULL AND archived_at IS NULL) OR (status = 'ARCHIVED' AND activated_at IS NOT NULL AND archived_at IS NOT NULL) OR (status = 'DRAFT' AND activated_at IS NULL AND archived_at IS NULL)", name='ck_late_fee_policy_status_timestamps'),
        sa.ForeignKeyConstraint(['department_id'], ['departments.id'], ondelete='RESTRICT'),
        sa.ForeignKeyConstraint(['academic_year_id'], ['academic_years.id'], ondelete='RESTRICT'),
        sa.ForeignKeyConstraint(['semester_id'], ['semesters.id'], ondelete='RESTRICT'),
        sa.PrimaryKeyConstraint('id')
    )
    with op.batch_alter_table('late_fee_policies', schema=None) as batch_op:
        batch_op.create_index('ix_late_fee_policy_department_id', ['department_id'], unique=False)
        batch_op.create_index('ix_late_fee_policy_academic_year_id', ['academic_year_id'], unique=False)
        batch_op.create_index('ix_late_fee_policy_semester_id', ['semester_id'], unique=False)
        batch_op.create_index('uq_late_fee_policy_active_scope', ['department_id', 'academic_year_id', 'semester_id'], unique=True, postgresql_where=sa.text("status = 'ACTIVE'"), sqlite_where=sa.text("status = 'ACTIVE'"))
        batch_op.create_index('ix_late_fee_policy_scope_status', ['department_id', 'academic_year_id', 'semester_id', 'status'], unique=False)

    op.create_table('fee_late_fees',
        sa.Column('invoice_id', sa.UUID(), nullable=False),
        sa.Column('student_id', sa.UUID(), nullable=False),
        sa.Column('policy_id', sa.UUID(), nullable=False),
        sa.Column('grace_days', sa.Integer(), nullable=False),
        sa.Column('late_fee_type', sa.String(length=20), nullable=False),
        sa.Column('flat_amount', sa.Numeric(precision=12, scale=2), nullable=True),
        sa.Column('percent', sa.Numeric(precision=12, scale=4), nullable=True),
        sa.Column('max_late_fee', sa.Numeric(precision=12, scale=2), nullable=True),
        sa.Column('base_amount', sa.Numeric(precision=14, scale=2), nullable=False),
        sa.Column('computed_amount', sa.Numeric(precision=14, scale=2), nullable=False),
        sa.Column('reason', sa.String(length=500), nullable=False),
        sa.Column('status', sa.String(length=20), nullable=False),
        sa.Column('late_fee_invoice_id', sa.UUID(), nullable=True),
        sa.Column('applied_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('applied_by', sa.UUID(), nullable=False),
        sa.Column('voided_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('voided_by', sa.UUID(), nullable=True),
        sa.Column('void_reason', sa.String(length=500), nullable=True),
        sa.Column('id', sa.UUID(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint('base_amount >= 0 AND computed_amount >= 0 AND computed_amount <= base_amount', name='ck_fee_late_fee_amounts'),
        sa.CheckConstraint("status IN ('ACTIVE', 'VOID')", name='ck_fee_late_fee_status'),
        sa.CheckConstraint('length(trim(reason)) > 0', name='ck_fee_late_fee_reason_nonblank'),
        sa.CheckConstraint("(status = 'VOID' AND voided_at IS NOT NULL AND voided_by IS NOT NULL AND void_reason IS NOT NULL AND length(trim(void_reason)) > 0) OR (status = 'ACTIVE' AND voided_at IS NULL AND voided_by IS NULL AND void_reason IS NULL)", name='ck_fee_late_fee_void_state'),
        sa.ForeignKeyConstraint(['invoice_id'], ['fee_invoices.id'], ondelete='RESTRICT'),
        sa.ForeignKeyConstraint(['student_id'], ['students.id'], ondelete='RESTRICT'),
        sa.ForeignKeyConstraint(['policy_id'], ['late_fee_policies.id'], ondelete='RESTRICT'),
        sa.ForeignKeyConstraint(['late_fee_invoice_id'], ['fee_invoices.id'], ondelete='RESTRICT'),
        sa.ForeignKeyConstraint(['applied_by'], ['users.id'], ondelete='RESTRICT'),
        sa.ForeignKeyConstraint(['voided_by'], ['users.id'], ondelete='RESTRICT'),
        sa.PrimaryKeyConstraint('id')
    )
    with op.batch_alter_table('fee_late_fees', schema=None) as batch_op:
        batch_op.create_index('ix_fee_late_fee_invoice_status', ['invoice_id', 'status'], unique=False)
        batch_op.create_index('ix_fee_late_fee_student_status', ['student_id', 'status'], unique=False)

    with op.batch_alter_table('fee_invoice_lines', schema=None) as batch_op:
        batch_op.drop_index('uq_fee_invoice_line_active_charge')
        batch_op.alter_column(
            'charge_id',
            existing_type=sa.UUID(),
            nullable=True,
        )
        batch_op.create_index(
            'uq_fee_invoice_line_active_charge',
            ['charge_id'],
            unique=True,
            postgresql_where=sa.text("status = 'ACTIVE'"),
            sqlite_where=sa.text("status = 'ACTIVE'"),
        )
        batch_op.add_column(
            sa.Column('late_fee_id', sa.UUID(), nullable=True)
        )
        batch_op.create_check_constraint(
            'ck_fee_invoice_line_source',
            "(charge_id IS NOT NULL AND late_fee_id IS NULL) OR "
            "(charge_id IS NULL AND late_fee_id IS NOT NULL)",
        )
        batch_op.create_index(
            'ix_fee_invoice_line_late_fee_id',
            ['late_fee_id'],
            unique=False,
        )
        batch_op.create_index(
            'uq_fee_invoice_line_active_late_fee',
            ['late_fee_id'],
            unique=True,
            postgresql_where=sa.text("status = 'ACTIVE'"),
            sqlite_where=sa.text("status = 'ACTIVE'"),
        )
        batch_op.create_foreign_key(
            'fk_fee_invoice_line_late_fee',
            'fee_late_fees',
            ['late_fee_id'],
            ['id'],
            ondelete='RESTRICT',
        )


def downgrade():
    with op.batch_alter_table('fee_invoice_lines', schema=None) as batch_op:
        batch_op.drop_constraint('fk_fee_invoice_line_late_fee', type_='foreignkey')
        batch_op.drop_index('uq_fee_invoice_line_active_late_fee')
        batch_op.drop_index('ix_fee_invoice_line_late_fee_id')
        batch_op.drop_constraint('ck_fee_invoice_line_source', type_='check')
        batch_op.drop_column('late_fee_id')
        batch_op.drop_index('uq_fee_invoice_line_active_charge')
        batch_op.alter_column(
            'charge_id',
            existing_type=sa.UUID(),
            nullable=False,
        )
        batch_op.create_index(
            'uq_fee_invoice_line_active_charge',
            ['charge_id'],
            unique=True,
            postgresql_where=sa.text("status = 'ACTIVE'"),
            sqlite_where=sa.text("status = 'ACTIVE'"),
        )

    with op.batch_alter_table('fee_late_fees', schema=None) as batch_op:
        batch_op.drop_index('ix_fee_late_fee_student_status')
        batch_op.drop_index('ix_fee_late_fee_invoice_status')

    op.drop_table('fee_late_fees')

    with op.batch_alter_table('late_fee_policies', schema=None) as batch_op:
        batch_op.drop_index('ix_late_fee_policy_scope_status')
        batch_op.drop_index('uq_late_fee_policy_active_scope')
        batch_op.drop_index('ix_late_fee_policy_semester_id')
        batch_op.drop_index('ix_late_fee_policy_academic_year_id')
        batch_op.drop_index('ix_late_fee_policy_department_id')

    op.drop_table('late_fee_policies')
