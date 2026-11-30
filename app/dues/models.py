from decimal import Decimal

from app.extensions import db
from app.models.base import BaseModel, UUIDMixin


class LateFeePolicy(UUIDMixin, BaseModel):
    __tablename__ = "late_fee_policies"

    __table_args__ = (
        db.CheckConstraint(
            "grace_days >= 0",
            name="ck_late_fee_policy_grace_days",
        ),
        db.CheckConstraint(
            "late_fee_type IN ('FLAT', 'PERCENT')",
            name="ck_late_fee_policy_type",
        ),
        db.CheckConstraint(
            "flat_amount > 0",
            name="ck_late_fee_policy_flat_amount",
        ),
        db.CheckConstraint(
            "percent > 0 AND percent <= 100",
            name="ck_late_fee_policy_percent",
        ),
        db.CheckConstraint(
            "max_late_fee > 0",
            name="ck_late_fee_policy_max",
        ),
        db.CheckConstraint(
            "(late_fee_type = 'FLAT' AND flat_amount IS NOT NULL "
            "AND percent IS NULL) OR "
            "(late_fee_type = 'PERCENT' AND percent IS NOT NULL "
            "AND flat_amount IS NULL)",
            name="ck_late_fee_policy_amount_source",
        ),
        db.CheckConstraint(
            "status IN ('DRAFT', 'ACTIVE', 'ARCHIVED')",
            name="ck_late_fee_policy_status",
        ),
        db.CheckConstraint(
            "(status = 'ACTIVE' AND activated_at IS NOT NULL "
            "AND archived_at IS NULL) OR "
            "(status = 'ARCHIVED' AND activated_at IS NOT NULL "
            "AND archived_at IS NOT NULL) OR "
            "(status = 'DRAFT' AND activated_at IS NULL "
            "AND archived_at IS NULL)",
            name="ck_late_fee_policy_status_timestamps",
        ),
        db.Index(
            "uq_late_fee_policy_active_scope",
            "department_id",
            "academic_year_id",
            "semester_id",
            unique=True,
            postgresql_where=db.text("status = 'ACTIVE'"),
            sqlite_where=db.text("status = 'ACTIVE'"),
        ),
        db.Index(
            "ix_late_fee_policy_scope_status",
            "department_id",
            "academic_year_id",
            "semester_id",
            "status",
        ),
    )

    department_id = db.Column(
        db.UUID(as_uuid=True),
        db.ForeignKey("departments.id", ondelete="RESTRICT"),
        nullable=False,
    )
    academic_year_id = db.Column(
        db.UUID(as_uuid=True),
        db.ForeignKey("academic_years.id", ondelete="RESTRICT"),
        nullable=False,
    )
    semester_id = db.Column(
        db.UUID(as_uuid=True),
        db.ForeignKey("semesters.id", ondelete="RESTRICT"),
        nullable=False,
    )
    grace_days = db.Column(
        db.Integer,
        nullable=False,
        default=0,
        server_default="0",
    )
    late_fee_type = db.Column(db.String(20), nullable=False)
    flat_amount = db.Column(db.Numeric(12, 2), nullable=True)
    percent = db.Column(db.Numeric(12, 4), nullable=True)
    max_late_fee = db.Column(db.Numeric(12, 2), nullable=True)
    status = db.Column(
        db.String(20),
        nullable=False,
        default="DRAFT",
        server_default="DRAFT",
    )
    activated_at = db.Column(db.DateTime(timezone=True), nullable=True)
    archived_at = db.Column(db.DateTime(timezone=True), nullable=True)

    department = db.relationship("Department", lazy="selectin")
    academic_year = db.relationship("AcademicYear", lazy="selectin")
    semester = db.relationship("Semester", lazy="selectin")


class FeeLateFee(UUIDMixin, BaseModel):
    __tablename__ = "fee_late_fees"

    __table_args__ = (
        db.CheckConstraint(
            "base_amount >= 0 AND computed_amount >= 0 "
            "AND computed_amount <= base_amount",
            name="ck_fee_late_fee_amounts",
        ),
        db.CheckConstraint(
            "status IN ('ACTIVE', 'VOID')",
            name="ck_fee_late_fee_status",
        ),
        db.CheckConstraint(
            "length(trim(reason)) > 0",
            name="ck_fee_late_fee_reason_nonblank",
        ),
        db.CheckConstraint(
            "(status = 'VOID' AND voided_at IS NOT NULL "
            "AND voided_by IS NOT NULL AND void_reason IS NOT NULL "
            "AND length(trim(void_reason)) > 0) OR "
            "(status = 'ACTIVE' AND voided_at IS NULL "
            "AND voided_by IS NULL AND void_reason IS NULL)",
            name="ck_fee_late_fee_void_state",
        ),
        db.Index(
            "ix_fee_late_fee_invoice_status",
            "invoice_id",
            "status",
        ),
        db.Index(
            "ix_fee_late_fee_student_status",
            "student_id",
            "status",
        ),
    )

    invoice_id = db.Column(
        db.UUID(as_uuid=True),
        db.ForeignKey("fee_invoices.id", ondelete="RESTRICT"),
        nullable=False,
    )
    student_id = db.Column(
        db.UUID(as_uuid=True),
        db.ForeignKey("students.id", ondelete="RESTRICT"),
        nullable=False,
    )
    policy_id = db.Column(
        db.UUID(as_uuid=True),
        db.ForeignKey("late_fee_policies.id", ondelete="RESTRICT"),
        nullable=False,
    )
    grace_days = db.Column(db.Integer, nullable=False, default=0)
    late_fee_type = db.Column(db.String(20), nullable=False)
    flat_amount = db.Column(db.Numeric(12, 2), nullable=True)
    percent = db.Column(db.Numeric(12, 4), nullable=True)
    max_late_fee = db.Column(db.Numeric(12, 2), nullable=True)
    base_amount = db.Column(db.Numeric(14, 2), nullable=False)
    computed_amount = db.Column(db.Numeric(14, 2), nullable=False)
    reason = db.Column(db.String(500), nullable=False)
    status = db.Column(
        db.String(20),
        nullable=False,
        default="ACTIVE",
        server_default="ACTIVE",
    )
    late_fee_invoice_id = db.Column(
        db.UUID(as_uuid=True),
        db.ForeignKey("fee_invoices.id", ondelete="RESTRICT"),
        nullable=True,
    )
    applied_at = db.Column(db.DateTime(timezone=True), nullable=False)
    applied_by = db.Column(
        db.UUID(as_uuid=True),
        db.ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
    )
    voided_at = db.Column(db.DateTime(timezone=True), nullable=True)
    voided_by = db.Column(
        db.UUID(as_uuid=True),
        db.ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=True,
    )
    void_reason = db.Column(db.String(500), nullable=True)

    invoice = db.relationship(
        "FeeInvoice",
        lazy="selectin",
        foreign_keys=[invoice_id],
    )
    student = db.relationship("Student", lazy="selectin")
    policy = db.relationship("LateFeePolicy", lazy="selectin")
    late_fee_invoice = db.relationship(
        "FeeInvoice",
        lazy="selectin",
        foreign_keys=[late_fee_invoice_id],
    )
    applicant = db.relationship(
        "User",
        foreign_keys=[applied_by],
        lazy="selectin",
    )
    voiding_user = db.relationship(
        "User",
        foreign_keys=[voided_by],
        lazy="selectin",
    )
