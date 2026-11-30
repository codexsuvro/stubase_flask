from sqlalchemy import func, select
from sqlalchemy.orm import selectinload

from app.extensions import db
from app.dues.models import FeeLateFee, LateFeePolicy
from app.finance.models import FeeInvoice, FeeInvoiceLine, StudentFeeCharge
from app.models.student import Student


def get_late_fee_policy_by_id(policy_id, for_update=False):
    statement = (
        select(LateFeePolicy).where(LateFeePolicy.id == policy_id)
    )
    if for_update:
        statement = statement.with_for_update()
    return db.session.scalar(statement)


def has_active_late_fee_policy(policy, exclude_id=None):
    statement = select(LateFeePolicy.id).where(
        LateFeePolicy.department_id == policy.department_id,
        LateFeePolicy.academic_year_id == policy.academic_year_id,
        LateFeePolicy.semester_id == policy.semester_id,
        LateFeePolicy.status == "ACTIVE",
    )
    if exclude_id is not None:
        statement = statement.where(LateFeePolicy.id != exclude_id)
    return db.session.scalar(statement) is not None


def get_active_late_fee_policy(department_id, academic_year_id, semester_id):
    return db.session.scalar(
        select(LateFeePolicy).where(
            LateFeePolicy.department_id == department_id,
            LateFeePolicy.academic_year_id == academic_year_id,
            LateFeePolicy.semester_id == semester_id,
            LateFeePolicy.status == "ACTIVE",
        )
    )


def list_late_fee_policies(
    page=1,
    per_page=20,
    department_id=None,
    academic_year_id=None,
    semester_id=None,
    status=None,
):
    statement = select(LateFeePolicy)
    for column, value in (
        (LateFeePolicy.department_id, department_id),
        (LateFeePolicy.academic_year_id, academic_year_id),
        (LateFeePolicy.semester_id, semester_id),
        (LateFeePolicy.status, status),
    ):
        if value is not None:
            statement = statement.where(column == value)

    total_records = db.session.scalar(
        select(func.count()).select_from(
            statement.order_by(None).subquery()
        )
    ) or 0
    items = db.session.scalars(
        statement.order_by(
            LateFeePolicy.created_at.desc(),
            LateFeePolicy.id.desc(),
        )
        .limit(per_page)
        .offset((page - 1) * per_page)
    ).all()
    total_pages = (
        (total_records + per_page - 1) // per_page
        if total_records
        else 0
    )
    return {
        "items": items,
        "pagination": {
            "page": page,
            "per_page": per_page,
            "total_records": total_records,
            "total_pages": total_pages,
            "has_next": page < total_pages,
            "has_previous": page > 1,
        },
    }


def get_late_fee_by_id(late_fee_id, for_update=False):
    statement = select(FeeLateFee).where(FeeLateFee.id == late_fee_id)
    if for_update:
        statement = statement.with_for_update()
    return db.session.scalar(statement)


def list_late_fees(
    page=1,
    per_page=20,
    invoice_id=None,
    student_id=None,
    status=None,
):
    statement = select(FeeLateFee)
    for column, value in (
        (FeeLateFee.invoice_id, invoice_id),
        (FeeLateFee.student_id, student_id),
        (FeeLateFee.status, status),
    ):
        if value is not None:
            statement = statement.where(column == value)

    total_records = db.session.scalar(
        select(func.count()).select_from(
            statement.order_by(None).subquery()
        )
    ) or 0
    items = db.session.scalars(
        statement.order_by(
            FeeLateFee.applied_at.desc(),
            FeeLateFee.id.desc(),
        )
        .limit(per_page)
        .offset((page - 1) * per_page)
    ).all()
    total_pages = (
        (total_records + per_page - 1) // per_page
        if total_records
        else 0
    )
    return {
        "items": items,
        "pagination": {
            "page": page,
            "per_page": per_page,
            "total_records": total_records,
            "total_pages": total_pages,
            "has_next": page < total_pages,
            "has_previous": page > 1,
        },
    }


def get_student_due_statement_data(student_id):
    active_invoiced_charge_ids = select(FeeInvoiceLine.charge_id).where(
        FeeInvoiceLine.status == "ACTIVE"
    )
    uninvoiced_charges = db.session.scalars(
        select(StudentFeeCharge)
        .options(selectinload(StudentFeeCharge.adjustments))
        .where(
            StudentFeeCharge.student_id == student_id,
            StudentFeeCharge.status == "OPEN",
            StudentFeeCharge.id.not_in(active_invoiced_charge_ids),
        )
        .order_by(StudentFeeCharge.created_at, StudentFeeCharge.id)
    ).all()
    charges = [
        charge
        for charge in uninvoiced_charges
        if charge.balance_due > 0
    ]
    invoices = db.session.scalars(
        select(FeeInvoice)
        .where(FeeInvoice.student_id == student_id)
        .order_by(FeeInvoice.issued_at.desc(), FeeInvoice.id.desc())
    ).all()
    late_fees = db.session.scalars(
        select(FeeLateFee)
        .where(FeeLateFee.student_id == student_id)
        .order_by(FeeLateFee.applied_at.desc(), FeeLateFee.id.desc())
    ).all()
    return {
        "charges": charges,
        "invoices": invoices,
        "late_fees": late_fees,
    }


def list_due_summary_invoices(
    department_id=None,
    academic_year_id=None,
    semester_id=None,
):
    statement = (
        select(FeeInvoice)
        .join(Student, Student.id == FeeInvoice.student_id)
        .where(FeeInvoice.status == "ISSUED")
    )
    if department_id is not None:
        statement = statement.where(Student.department_id == department_id)
    if academic_year_id is not None:
        statement = statement.where(
            FeeInvoice.academic_year_id == academic_year_id
        )
    if semester_id is not None:
        statement = statement.where(FeeInvoice.semester_id == semester_id)
    return db.session.scalars(statement).all()
