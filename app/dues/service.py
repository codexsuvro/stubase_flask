from datetime import UTC, date, datetime, timedelta
from decimal import Decimal, ROUND_HALF_UP
from uuid import UUID, uuid4

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from flask import current_app

from app.extensions import db
from app.dues.models import FeeLateFee, LateFeePolicy
from app.dues.repository import (
    get_active_late_fee_policy,
    get_late_fee_by_id,
    get_late_fee_policy_by_id,
    get_student_due_statement_data,
    has_active_late_fee_policy,
    list_due_summary_invoices,
    list_late_fee_policies,
    list_late_fees,
)
from app.finance.models import FeeInvoice, FeeInvoiceLine
from app.finance.pdf import generate_invoice_pdf
from app.finance.storage import (
    FinanceStorageError,
    delete_invoice_pdf,
    store_invoice_pdf,
)
from app.models.academic_year import AcademicYear
from app.models.department import Department
from app.models.semester import Semester
from app.models.student import Student


MAX_MONEY = Decimal("999999999999.99")
CENTS = Decimal("0.01")


class DuesModuleError(Exception):
    status_code = 422


class LateFeePolicyNotFoundError(DuesModuleError):
    status_code = 404


class LateFeePolicyConflictError(DuesModuleError):
    status_code = 409


class InvalidLateFeePolicyStateError(DuesModuleError):
    status_code = 409


class LateFeePolicyValidationError(DuesModuleError):
    status_code = 422


class LateFeeNotFoundError(DuesModuleError):
    status_code = 404


class LateFeeConflictError(DuesModuleError):
    status_code = 409


class LateFeeStorageUnavailableError(DuesModuleError):
    status_code = 503


class LateFeeValidationError(DuesModuleError):
    status_code = 422


def _quantize(value):
    return value.quantize(CENTS, rounding=ROUND_HALF_UP)


def _commit_late_fee_policy(conflict_message):
    try:
        db.session.commit()
    except IntegrityError as exc:
        db.session.rollback()
        raise LateFeePolicyConflictError(conflict_message) from exc
    except Exception:
        db.session.rollback()
        raise


def _delete_invoice_object_after_failure(object_key):
    try:
        delete_invoice_pdf(object_key)
    except FinanceStorageError:
        current_app.logger.exception(
            "Could not remove late-fee invoice PDF object %s after a "
            "database failure.",
            object_key,
        )


def _validate_policy_scope(
    department_id,
    academic_year_id,
    semester_id,
):
    department = db.session.get(Department, department_id)
    if department is None:
        raise LateFeePolicyNotFoundError("Department not found.")

    academic_year = db.session.get(AcademicYear, academic_year_id)
    if academic_year is None:
        raise LateFeePolicyNotFoundError("Academic year not found.")

    semester = db.session.get(Semester, semester_id)
    if semester is None:
        raise LateFeePolicyNotFoundError("Semester not found.")
    if semester.academic_year_id != academic_year.id:
        raise LateFeePolicyConflictError(
            "The selected semester does not belong to the academic year."
        )
    if academic_year.status == "COMPLETED" or semester.status == "COMPLETED":
        raise InvalidLateFeePolicyStateError(
            "Late fee policies cannot target a completed academic year or "
            "semester."
        )
    return department, academic_year, semester


def _normalize_amount_fields(policy, data):
    fee_type = data.get("late_fee_type", policy.late_fee_type)
    flat_amount = data.get("flat_amount", policy.flat_amount)
    percent = data.get("percent", policy.percent)
    max_late_fee = data.get("max_late_fee", policy.max_late_fee)

    if fee_type == "FLAT":
        if flat_amount is None:
            raise LateFeePolicyValidationError(
                "A FLAT policy requires a positive flat_amount."
            )
        if flat_amount <= 0:
            raise LateFeePolicyValidationError(
                "flat_amount must be positive."
            )
        percent = None
        max_late_fee = None
    elif fee_type == "PERCENT":
        if percent is None:
            raise LateFeePolicyValidationError(
                "A PERCENT policy requires a positive percent."
            )
        if not (0 < percent <= 100):
            raise LateFeePolicyValidationError(
                "percent must be between 0 and 100."
            )
        flat_amount = None
    else:
        raise LateFeePolicyValidationError(
            "late_fee_type must be FLAT or PERCENT."
        )

    if max_late_fee is not None and max_late_fee <= 0:
        raise LateFeePolicyValidationError(
            "max_late_fee must be positive when provided."
        )

    policy.late_fee_type = fee_type
    policy.flat_amount = _quantize(flat_amount) if flat_amount is not None else None
    policy.percent = percent
    policy.max_late_fee = (
        _quantize(max_late_fee) if max_late_fee is not None else None
    )
    return policy


_AMOUNT_FIELDS = ("late_fee_type", "flat_amount", "percent", "max_late_fee")


def create_late_fee_policy(data, actor_user_id):
    del actor_user_id
    _validate_policy_scope(
        data["department_id"],
        data["academic_year_id"],
        data["semester_id"],
    )
    policy = LateFeePolicy(
        department_id=data["department_id"],
        academic_year_id=data["academic_year_id"],
        semester_id=data["semester_id"],
        grace_days=data.get("grace_days", 0),
        status="DRAFT",
    )
    _normalize_amount_fields(policy, data)
    db.session.add(policy)
    _commit_late_fee_policy(
        "An active late fee policy already exists for this scope."
    )
    return get_late_fee_policy_by_id(policy.id)


def get_late_fee_policy(policy_id):
    policy = get_late_fee_policy_by_id(policy_id)
    if policy is None:
        raise LateFeePolicyNotFoundError("Late fee policy not found.")
    return policy


def get_late_fee_policies(
    page=1,
    per_page=20,
    department_id=None,
    academic_year_id=None,
    semester_id=None,
    status=None,
):
    return list_late_fee_policies(
        page=page,
        per_page=per_page,
        department_id=department_id,
        academic_year_id=academic_year_id,
        semester_id=semester_id,
        status=status,
    )


def update_late_fee_policy(policy_id, data, actor_user_id):
    del actor_user_id
    policy = get_late_fee_policy_by_id(policy_id, for_update=True)
    if policy is None:
        raise LateFeePolicyNotFoundError("Late fee policy not found.")
    if policy.status != "DRAFT":
        raise InvalidLateFeePolicyStateError(
            "Only DRAFT late fee policies can be updated."
        )

    if "grace_days" in data:
        policy.grace_days = data["grace_days"]
    if any(field in data for field in _AMOUNT_FIELDS):
        _normalize_amount_fields(policy, data)

    _commit_late_fee_policy("Late fee policy update failed.")
    return get_late_fee_policy_by_id(policy.id)


def activate_late_fee_policy(policy_id, actor_user_id):
    del actor_user_id
    policy = get_late_fee_policy_by_id(policy_id, for_update=True)
    if policy is None:
        raise LateFeePolicyNotFoundError("Late fee policy not found.")
    if policy.status != "DRAFT":
        raise InvalidLateFeePolicyStateError(
            "Only DRAFT late fee policies can be activated."
        )
    if policy.flat_amount is None and policy.percent is None:
        raise InvalidLateFeePolicyStateError(
            "A policy must define a late fee amount before activation."
        )
    _validate_policy_scope(
        policy.department_id,
        policy.academic_year_id,
        policy.semester_id,
    )
    if has_active_late_fee_policy(policy, exclude_id=policy.id):
        raise LateFeePolicyConflictError(
            "An active late fee policy already exists for this scope. Archive "
            "it before activating this one."
        )

    policy.status = "ACTIVE"
    policy.activated_at = datetime.now(UTC)
    _commit_late_fee_policy(
        "An active late fee policy already exists for this scope."
    )
    return get_late_fee_policy_by_id(policy.id)


def archive_late_fee_policy(policy_id, actor_user_id):
    del actor_user_id
    policy = get_late_fee_policy_by_id(policy_id, for_update=True)
    if policy is None:
        raise LateFeePolicyNotFoundError("Late fee policy not found.")
    if policy.status == "ARCHIVED":
        return policy

    policy.status = "ARCHIVED"
    policy.archived_at = datetime.now(UTC)
    try:
        db.session.commit()
    except Exception:
        db.session.rollback()
        raise
    return get_late_fee_policy_by_id(policy.id)


def get_late_fee(late_fee_id):
    late_fee = get_late_fee_by_id(late_fee_id)
    if late_fee is None:
        raise LateFeeNotFoundError("Late fee not found.")
    return late_fee


def get_late_fees(
    page=1,
    per_page=20,
    invoice_id=None,
    student_id=None,
    status=None,
):
    return list_late_fees(
        page=page,
        per_page=per_page,
        invoice_id=invoice_id,
        student_id=student_id,
        status=status,
    )


def _compute_late_fee_amount(policy, base):
    if policy.late_fee_type == "FLAT":
        amount = Decimal(policy.flat_amount)
    else:
        amount = base * Decimal(policy.percent) / Decimal(100)
        if policy.max_late_fee is not None:
            amount = min(amount, Decimal(policy.max_late_fee))
    amount = _quantize(amount)
    # A late fee can never exceed the outstanding balance it is levied on.
    amount = min(amount, base)
    return amount


def apply_late_fee(invoice_id, data, actor_user_id):
    invoice = db.session.get(FeeInvoice, invoice_id)
    if invoice is None:
        raise LateFeeNotFoundError("Invoice not found.")
    if invoice.status != "ISSUED":
        raise LateFeeConflictError(
            "Late fees can be applied only to ISSUED invoices."
        )
    if invoice.balance_due <= 0:
        raise LateFeeConflictError(
            "An invoice with no outstanding balance cannot incur a late fee."
        )

    is_late_fee_invoice = (
        db.session.scalar(
            select(FeeInvoiceLine.id)
            .where(
                FeeInvoiceLine.invoice_id == invoice.id,
                FeeInvoiceLine.status == "ACTIVE",
                FeeInvoiceLine.late_fee_id.is_not(None),
            )
            .limit(1)
        )
        is not None
    )
    if is_late_fee_invoice:
        raise LateFeeConflictError(
            "A late fee cannot be applied to a late-fee invoice."
        )

    student = invoice.student
    policy = get_active_late_fee_policy(
        student.department_id,
        invoice.academic_year_id,
        invoice.semester_id,
    )
    if policy is None:
        raise LateFeeConflictError(
            "No active late fee policy exists for this student's scope."
        )

    reference_date = invoice.due_date or invoice.issued_at.date()
    deadline = reference_date + timedelta(days=policy.grace_days)
    if date.today() <= deadline:
        raise LateFeeConflictError(
            "The invoice is not yet past its late-fee deadline."
        )

    base = invoice.balance_due
    amount = _compute_late_fee_amount(policy, base)
    if amount <= 0:
        raise LateFeeConflictError(
            "The computed late fee is zero; nothing to apply."
        )
    if amount > MAX_MONEY:
        raise LateFeeValidationError(
            "The computed late fee exceeds the supported maximum amount."
        )

    actor_uuid = UUID(str(actor_user_id))
    now = datetime.now(UTC)
    late_fee_invoice_id = uuid4()
    late_fee_id = uuid4()
    pdf_object_key = f"finance/invoices/{late_fee_invoice_id}.pdf"

    late_fee = FeeLateFee(
        id=late_fee_id,
        invoice_id=invoice.id,
        student_id=student.id,
        policy_id=policy.id,
        grace_days=policy.grace_days,
        late_fee_type=policy.late_fee_type,
        flat_amount=policy.flat_amount,
        percent=policy.percent,
        max_late_fee=policy.max_late_fee,
        base_amount=base,
        computed_amount=amount,
        reason=data["reason"].strip(),
        status="ACTIVE",
        late_fee_invoice_id=late_fee_invoice_id,
        applied_at=now,
        applied_by=actor_uuid,
    )
    late_fee_invoice = FeeInvoice(
        id=late_fee_invoice_id,
        invoice_number=(
            f"LTF-{now:%Y%m%d}-{late_fee_invoice_id.hex[:12].upper()}"
        ),
        student_id=student.id,
        academic_year_id=invoice.academic_year_id,
        semester_id=invoice.semester_id,
        currency_code=invoice.currency_code,
        total_amount=amount,
        issued_at=now,
        issued_by=actor_uuid,
        due_date=None,
        pdf_object_key=pdf_object_key,
        status="ISSUED",
    )
    late_fee_line = FeeInvoiceLine(
        invoice_id=late_fee_invoice_id,
        late_fee_id=late_fee_id,
        fee_code="LATE_FEE",
        item_code="LATE_FEE",
        item_name="Late Fee",
        item_description=f"Late fee on invoice {invoice.invoice_number}",
        gross_amount=amount,
        adjustment_amount=Decimal("0.00"),
        amount_due=amount,
        status="ACTIVE",
    )
    late_fee_invoice.lines.append(late_fee_line)

    db.session.add(late_fee)
    db.session.add(late_fee_invoice)
    object_stored = False
    try:
        db.session.flush()
        pdf_buffer = generate_invoice_pdf(late_fee_invoice)
        store_invoice_pdf(pdf_object_key, pdf_buffer.getvalue())
        object_stored = True
        db.session.commit()
    except FinanceStorageError as exc:
        db.session.rollback()
        raise LateFeeStorageUnavailableError(str(exc)) from exc
    except IntegrityError as exc:
        db.session.rollback()
        if object_stored:
            _delete_invoice_object_after_failure(pdf_object_key)
        raise LateFeeConflictError(
            "This invoice's due status changed concurrently. Refresh and retry."
        ) from exc
    except Exception:
        db.session.rollback()
        if object_stored:
            _delete_invoice_object_after_failure(pdf_object_key)
        raise
    return get_late_fee_by_id(late_fee.id)


def void_late_fee(late_fee_id, actor_user_id, reason):
    late_fee = get_late_fee_by_id(late_fee_id, for_update=True)
    if late_fee is None:
        raise LateFeeNotFoundError("Late fee not found.")
    if late_fee.status == "VOID":
        return late_fee

    late_fee_invoice = (
        db.session.get(FeeInvoice, late_fee.late_fee_invoice_id)
        if late_fee.late_fee_invoice_id is not None
        else None
    )
    if late_fee_invoice is not None and late_fee_invoice.payments:
        raise LateFeeConflictError(
            "A late fee with recorded payments cannot be voided."
        )

    now = datetime.now(UTC)
    actor_uuid = UUID(str(actor_user_id))
    audit_reason = reason.strip()
    late_fee.status = "VOID"
    late_fee.voided_at = now
    late_fee.voided_by = actor_uuid
    late_fee.void_reason = audit_reason
    if late_fee_invoice is not None:
        late_fee_invoice.status = "VOID"
        late_fee_invoice.voided_at = now
        late_fee_invoice.voided_by = actor_uuid
        late_fee_invoice.void_reason = audit_reason
        for line in late_fee_invoice.lines:
            line.status = "VOID"

    try:
        db.session.commit()
    except Exception:
        db.session.rollback()
        raise
    return get_late_fee_by_id(late_fee.id)


def _statement_summary(student, data):
    open_charge_balance = sum(
        (charge.balance_due for charge in data["charges"]),
        Decimal("0.00"),
    )
    outstanding_invoices = [
        invoice
        for invoice in data["invoices"]
        if invoice.balance_due > 0
    ]
    invoiced_outstanding = sum(
        (invoice.balance_due for invoice in outstanding_invoices),
        Decimal("0.00"),
    )
    active_late_fees = [
        late_fee
        for late_fee in data["late_fees"]
        if late_fee.status == "ACTIVE"
    ]
    return {
        "student_id": student.id,
        "charges": data["charges"],
        "invoices": data["invoices"],
        "late_fees": data["late_fees"],
        "uninvoiced_charge_count": len(data["charges"]),
        "open_charge_balance": _quantize(open_charge_balance),
        "outstanding_invoice_count": len(outstanding_invoices),
        "invoiced_outstanding": _quantize(invoiced_outstanding),
        "active_late_fee_count": len(active_late_fees),
        "grand_total_due": _quantize(
            open_charge_balance + invoiced_outstanding
        ),
    }


def get_student_due_statement(student_id):
    student = db.session.get(Student, student_id)
    if student is None:
        raise LateFeeNotFoundError("Student not found.")
    data = get_student_due_statement_data(student_id)
    return _statement_summary(student, data)


def get_due_summary(
    department_id=None,
    academic_year_id=None,
    semester_id=None,
    status=None,
):
    invoices = list_due_summary_invoices(
        department_id=department_id,
        academic_year_id=academic_year_id,
        semester_id=semester_id,
    )
    today = date.today()
    entries = []
    overdue_amount = Decimal("0.00")
    open_amount = Decimal("0.00")
    for invoice in invoices:
        outstanding = invoice.balance_due
        if outstanding <= 0:
            continue
        reference_date = invoice.due_date or invoice.issued_at.date()
        is_overdue = today > reference_date
        if status is not None:
            wanted = "OVERDUE" if status == "OVERDUE" else "OPEN"
            if wanted == "OVERDUE" and not is_overdue:
                continue
            if wanted == "OPEN" and is_overdue:
                continue
        entry = {
            "invoice": invoice,
            "outstanding": _quantize(outstanding),
            "is_overdue": is_overdue,
        }
        entries.append(entry)
        if is_overdue:
            overdue_amount += outstanding
        else:
            open_amount += outstanding

    total_outstanding = overdue_amount + open_amount
    return {
        "invoices": entries,
        "totals": {
            "overdue_count": sum(1 for e in entries if e["is_overdue"]),
            "open_count": sum(1 for e in entries if not e["is_overdue"]),
            "overdue_amount": _quantize(overdue_amount),
            "open_amount": _quantize(open_amount),
            "total_outstanding": _quantize(total_outstanding),
        },
        "filters": {
            "department_id": department_id,
            "academic_year_id": academic_year_id,
            "semester_id": semester_id,
            "status": status,
        },
    }


def get_my_due_summary(user_id):
    student = db.session.scalar(
        select(Student).where(Student.user_id == UUID(str(user_id)))
    )
    if student is None:
        raise LateFeeNotFoundError("Student profile not found.")
    return get_student_due_statement(student.id)
