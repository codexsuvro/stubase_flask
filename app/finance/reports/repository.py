"""Read-only ORM queries for finance reports."""

from __future__ import annotations

from datetime import UTC, date, datetime, time, timedelta
from decimal import Decimal

from sqlalchemy import func, or_, select
from sqlalchemy.orm import selectinload

from app.dues.models import FeeLateFee
from app.extensions import db
from app.finance.models import FeeAdjustment, FeeInvoice, FeeInvoiceLine
from app.models.academic_year import AcademicYear
from app.models.semester import Semester
from app.models.student import Student
from app.scholarships.models import ScholarshipAward, ScholarshipProgram


ZERO = Decimal("0.00")


def _resolve_year(academic_year_id=None, semester_id=None):
    if academic_year_id is not None:
        return academic_year_id
    if semester_id is not None:
        return db.session.scalar(
            select(Semester.academic_year_id).where(
                Semester.id == semester_id
            )
        )
    return db.session.scalar(
        select(AcademicYear.id)
        .where(AcademicYear.status == "ACTIVE")
        .order_by(AcademicYear.name.desc())
        .limit(1)
    )


def _date_range(column, from_date=None, to_date=None):
    clauses = []
    if from_date is not None:
        clauses.append(
            column >= datetime.combine(from_date, time.min, tzinfo=UTC)
        )
    if to_date is not None:
        if to_date == date.max:
            clauses.append(
                column
                <= datetime.combine(to_date, time.max, tzinfo=UTC)
            )
        else:
            clauses.append(
                column
                < datetime.combine(
                    to_date + timedelta(days=1),
                    time.min,
                    tzinfo=UTC,
                )
            )
    return clauses


def _invoice_statement(
    *,
    academic_year_id=None,
    semester_id=None,
    department_id=None,
    currency_code="INR",
    from_date=None,
    to_date=None,
):
    year_id = _resolve_year(academic_year_id, semester_id)
    statement = (
        select(FeeInvoice)
        .join(Student, Student.id == FeeInvoice.student_id)
        .options(
            selectinload(FeeInvoice.payments),
            selectinload(FeeInvoice.student).selectinload(Student.department),
        )
        .where(
            FeeInvoice.status == "ISSUED",
            FeeInvoice.currency_code == currency_code,
        )
    )
    if year_id is not None:
        statement = statement.where(FeeInvoice.academic_year_id == year_id)
    if semester_id is not None:
        statement = statement.where(FeeInvoice.semester_id == semester_id)
    if department_id is not None:
        statement = statement.where(Student.department_id == department_id)
    statement = statement.where(
        *_date_range(FeeInvoice.issued_at, from_date, to_date)
    )
    return statement, year_id


def _invoices(**filters):
    statement, year_id = _invoice_statement(**filters)
    return db.session.scalars(statement).all(), year_id


def _late_fees(
    *,
    academic_year_id=None,
    semester_id=None,
    department_id=None,
    currency_code="INR",
    from_date=None,
    to_date=None,
):
    year_id = _resolve_year(academic_year_id, semester_id)
    statement = (
        select(FeeLateFee)
        .join(FeeInvoice, FeeInvoice.id == FeeLateFee.invoice_id)
        .join(Student, Student.id == FeeLateFee.student_id)
        .options(
            selectinload(FeeLateFee.late_fee_invoice).selectinload(
                FeeInvoice.payments
            )
        )
        .where(
            FeeLateFee.status == "ACTIVE",
            FeeInvoice.currency_code == currency_code,
        )
    )
    if year_id is not None:
        statement = statement.where(FeeInvoice.academic_year_id == year_id)
    if semester_id is not None:
        statement = statement.where(FeeInvoice.semester_id == semester_id)
    if department_id is not None:
        statement = statement.where(Student.department_id == department_id)
    statement = statement.where(
        *_date_range(FeeLateFee.applied_at, from_date, to_date)
    )
    return db.session.scalars(statement).all()


def _awards(
    *,
    academic_year_id=None,
    semester_id=None,
    department_id=None,
    currency_code="INR",
    from_date=None,
    to_date=None,
):
    year_id = _resolve_year(academic_year_id, semester_id)
    statement = select(ScholarshipAward).where(
        ScholarshipAward.status == "ACTIVE",
        ScholarshipAward.currency_code == currency_code,
    )
    if year_id is not None:
        statement = statement.where(
            ScholarshipAward.academic_year_id == year_id
        )
    if semester_id is not None:
        statement = statement.where(
            ScholarshipAward.semester_id == semester_id
        )
    if department_id is not None:
        statement = statement.where(
            ScholarshipAward.department_id == department_id
        )
    statement = statement.where(
        *_date_range(ScholarshipAward.awarded_at, from_date, to_date)
    )
    return db.session.scalars(statement).all()


def _invoice_reference_date(invoice):
    return invoice.due_date or invoice.issued_at.date()


def _award_commitment(award):
    if award.award_type == "FIXED":
        return award.award_value
    return award.max_award_amount


def _applied_award_amount(award_ids):
    if not award_ids:
        return ZERO
    return (
        db.session.scalar(
            select(func.coalesce(func.sum(FeeAdjustment.amount), 0)).where(
                FeeAdjustment.scholarship_award_id.in_(award_ids),
                FeeAdjustment.kind == "SCHOLARSHIP",
                FeeAdjustment.status == "ACTIVE",
            )
        )
        or ZERO
    )


def _filter_metadata(year_id, semester_id, department_id, currency_code):
    return {
        "academic_year_id": str(year_id) if year_id else None,
        "semester_id": str(semester_id) if semester_id else None,
        "department_id": str(department_id) if department_id else None,
        "currency_code": currency_code,
    }


def get_summary(
    *,
    academic_year_id=None,
    semester_id=None,
    department_id=None,
    currency_code="INR",
    from_date=None,
    to_date=None,
    reference_date=None,
):
    filters = {
        "academic_year_id": academic_year_id,
        "semester_id": semester_id,
        "department_id": department_id,
        "currency_code": currency_code,
        "from_date": from_date,
        "to_date": to_date,
    }
    invoices, year_id = _invoices(**filters)
    invoice_ids = [invoice.id for invoice in invoices]
    total_gross = sum((invoice.total_amount for invoice in invoices), ZERO)
    total_paid = sum((invoice.amount_paid for invoice in invoices), ZERO)
    as_of_date = reference_date or date.today()
    overdue_count = sum(
        1
        for invoice in invoices
        if invoice.balance_due > ZERO
        and _invoice_reference_date(invoice) < as_of_date
    )

    late_fees = _late_fees(**filters)
    late_fees_charged = sum(
        (late_fee.computed_amount for late_fee in late_fees), ZERO
    )
    late_fees_collected = sum(
        (
            payment.amount
            for late_fee in late_fees
            if late_fee.late_fee_invoice is not None
            for payment in late_fee.late_fee_invoice.payments
        ),
        ZERO,
    )
    awards = _awards(**filters)
    scholarship_total_committed = ZERO
    has_unknown_commitment = False
    for award in awards:
        commitment = _award_commitment(award)
        if commitment is None:
            has_unknown_commitment = True
        else:
            scholarship_total_committed += commitment
    if has_unknown_commitment:
        scholarship_total_committed = None
    scholarship_total_applied = _applied_award_amount(
        [award.id for award in awards]
    )
    adjustments = []
    if invoice_ids:
        adjustments = db.session.execute(
            select(
                func.count(FeeInvoiceLine.id),
                func.coalesce(func.sum(FeeInvoiceLine.adjustment_amount), 0),
            ).where(
                FeeInvoiceLine.invoice_id.in_(invoice_ids),
                FeeInvoiceLine.status == "ACTIVE",
                FeeInvoiceLine.adjustment_amount > 0,
            )
        ).one()

    departments = {}
    for invoice in invoices:
        department = invoice.student.department
        row = departments.setdefault(
            department.id,
            {
                "id": department.id,
                "name": department.department_name,
                "invoice_count": 0,
                "invoice_total": ZERO,
                "total_paid": ZERO,
            },
        )
        row["invoice_count"] += 1
        row["invoice_total"] += invoice.total_amount
        row["total_paid"] += invoice.amount_paid
    by_department = [
        {
            **row,
            "outstanding": max(
                row["invoice_total"] - row["total_paid"], ZERO
            ),
        }
        for row in sorted(
            departments.values(),
            key=lambda item: item["name"].casefold(),
        )
    ]

    return {
        "generated_at": datetime.now(UTC),
        "filters": {
            **_filter_metadata(
                year_id, semester_id, department_id, currency_code
            ),
            "from_date": from_date,
            "to_date": to_date,
            "reference_date": as_of_date,
        },
        "kpis": {
            "invoices_issued": len(invoices),
            "invoice_total_gross": total_gross,
            "invoice_total_paid": total_paid,
            "invoice_outstanding": max(total_gross - total_paid, ZERO),
            "late_fees_charged": late_fees_charged,
            "late_fees_collected": late_fees_collected,
            "scholarship_awards_active": len(awards),
            "scholarship_total_committed": scholarship_total_committed,
            "scholarship_total_applied": scholarship_total_applied,
            "adjustments_granted_count": int(adjustments[0] or 0),
            "adjustments_granted_total": adjustments[1] or ZERO,
            "overdue_invoice_count": overdue_count,
            "collection_rate_pct": (
                round(float(total_paid / total_gross * 100), 2)
                if total_gross > ZERO
                else 0.0
            ),
        },
        "by_department": by_department,
    }


def get_trends(
    *,
    academic_year_id=None,
    semester_id=None,
    department_id=None,
    currency_code="INR",
    from_date=None,
    to_date=None,
):
    filters = {
        "academic_year_id": academic_year_id,
        "semester_id": semester_id,
        "department_id": department_id,
        "currency_code": currency_code,
        "from_date": from_date,
        "to_date": to_date,
    }
    invoices, _ = _invoices(**filters)
    merged = {}
    for invoice in invoices:
        month = invoice.issued_at.strftime("%Y-%m")
        row = merged.setdefault(
            month,
            {
                "month": month,
                "invoices_issued": 0,
                "invoice_total_gross": ZERO,
                "invoice_total_paid": ZERO,
                "invoice_outstanding": ZERO,
                "late_fees_charged": ZERO,
                "scholarship_committed": ZERO,
            },
        )
        row["invoices_issued"] += 1
        row["invoice_total_gross"] += invoice.total_amount
        row["invoice_total_paid"] += invoice.amount_paid
        row["invoice_outstanding"] += invoice.balance_due

    for late_fee in _late_fees(**filters):
        month = late_fee.applied_at.strftime("%Y-%m")
        row = merged.setdefault(
            month,
            {
                "month": month,
                "invoices_issued": 0,
                "invoice_total_gross": ZERO,
                "invoice_total_paid": ZERO,
                "invoice_outstanding": ZERO,
                "late_fees_charged": ZERO,
                "scholarship_committed": ZERO,
            },
        )
        row["late_fees_charged"] += late_fee.computed_amount

    for award in _awards(**filters):
        month = award.awarded_at.strftime("%Y-%m")
        row = merged.setdefault(
            month,
            {
                "month": month,
                "invoices_issued": 0,
                "invoice_total_gross": ZERO,
                "invoice_total_paid": ZERO,
                "invoice_outstanding": ZERO,
                "late_fees_charged": ZERO,
                "scholarship_committed": ZERO,
            },
        )
        commitment = _award_commitment(award)
        if commitment is None:
            row["scholarship_committed"] = None
        elif row["scholarship_committed"] is not None:
            row["scholarship_committed"] += commitment

    return sorted(merged.values(), key=lambda row: row["month"])


def get_collection_efficiency(
    *,
    academic_year_id=None,
    semester_id=None,
    department_id=None,
    currency_code="INR",
    reference_date=None,
):
    as_of_date = reference_date or date.today()
    invoices, _ = _invoices(
        academic_year_id=academic_year_id,
        semester_id=semester_id,
        department_id=department_id,
        currency_code=currency_code,
    )
    buckets = [
        {
            "bucket": "current",
            "label": "Current (not yet due)",
            "invoice_count": 0,
            "outstanding": ZERO,
        },
        {
            "bucket": "overdue_1_30",
            "label": "1-30 days overdue",
            "invoice_count": 0,
            "outstanding": ZERO,
        },
        {
            "bucket": "overdue_31_60",
            "label": "31-60 days overdue",
            "invoice_count": 0,
            "outstanding": ZERO,
        },
        {
            "bucket": "overdue_61_90",
            "label": "61-90 days overdue",
            "invoice_count": 0,
            "outstanding": ZERO,
        },
        {
            "bucket": "overdue_90plus",
            "label": "90+ days overdue",
            "invoice_count": 0,
            "outstanding": ZERO,
        },
    ]
    for invoice in invoices:
        balance = invoice.balance_due
        if balance <= ZERO:
            continue
        days_overdue = (as_of_date - _invoice_reference_date(invoice)).days
        if days_overdue <= 0:
            bucket_index = 0
        elif days_overdue <= 30:
            bucket_index = 1
        elif days_overdue <= 60:
            bucket_index = 2
        elif days_overdue <= 90:
            bucket_index = 3
        else:
            bucket_index = 4
        buckets[bucket_index]["invoice_count"] += 1
        buckets[bucket_index]["outstanding"] += balance

    return {
        "as_of_date": as_of_date,
        "currency_code": currency_code,
        "buckets": buckets,
        "total_outstanding": sum(
            (bucket["outstanding"] for bucket in buckets), ZERO
        ),
    }


def get_outstanding_breakdown(
    *,
    page=1,
    per_page=20,
    academic_year_id=None,
    semester_id=None,
    department_id=None,
    currency_code="INR",
    min_overdue_days=0,
):
    invoices, _ = _invoices(
        academic_year_id=academic_year_id,
        semester_id=semester_id,
        department_id=department_id,
        currency_code=currency_code,
    )
    today = date.today()
    by_student = {}
    for invoice in invoices:
        balance = invoice.balance_due
        if balance <= ZERO:
            continue
        days_overdue = max(
            (today - _invoice_reference_date(invoice)).days,
            0,
        )
        if days_overdue < min_overdue_days:
            continue
        student = invoice.student
        row = by_student.setdefault(
            student.id,
            {
                "student_id": student.id,
                "first_name": student.first_name,
                "last_name": student.last_name,
                "department": student.department.department_name,
                "currency_code": currency_code,
                "total_due": ZERO,
                "sample_invoice_id": invoice.id,
                "overdue_days": days_overdue,
                "_sample_balance": ZERO,
            },
        )
        row["total_due"] += balance
        row["overdue_days"] = max(row["overdue_days"], days_overdue)
        if balance > row["_sample_balance"]:
            row["sample_invoice_id"] = invoice.id
            row["_sample_balance"] = balance

    rows = sorted(
        by_student.values(),
        key=lambda item: (-item["total_due"], str(item["student_id"])),
    )
    total_records = len(rows)
    total_pages = (
        (total_records + per_page - 1) // per_page if total_records else 0
    )
    start = (page - 1) * per_page
    items = []
    for row in rows[start : start + per_page]:
        row.pop("_sample_balance", None)
        items.append(row)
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


def get_scholarship_utilization(
    *,
    academic_year_id=None,
    semester_id=None,
    department_id=None,
    currency_code="INR",
):
    year_id = _resolve_year(academic_year_id, semester_id)
    program_statement = select(ScholarshipProgram).where(
        ScholarshipProgram.currency_code == currency_code
    )
    if year_id is not None:
        program_statement = program_statement.where(
            ScholarshipProgram.academic_year_id == year_id
        )
    if semester_id is not None:
        program_statement = program_statement.where(
            ScholarshipProgram.semester_id == semester_id
        )
    if department_id is not None:
        program_statement = program_statement.where(
            or_(
                ScholarshipProgram.department_id == department_id,
                ScholarshipProgram.department_id.is_(None),
            )
        )
    programs = db.session.scalars(
        program_statement.order_by(ScholarshipProgram.code)
    ).all()
    program_ids = [program.id for program in programs]
    awards_by_program = {}
    awards = []
    active_award_ids = set()
    if program_ids:
        awards = db.session.scalars(
            select(ScholarshipAward).where(
                ScholarshipAward.program_id.in_(program_ids),
                ScholarshipAward.currency_code == currency_code,
                *(
                    [ScholarshipAward.academic_year_id == year_id]
                    if year_id is not None
                    else []
                ),
                *(
                    [ScholarshipAward.semester_id == semester_id]
                    if semester_id is not None
                    else []
                ),
                *(
                    [ScholarshipAward.department_id == department_id]
                    if department_id is not None
                    else []
                ),
            )
        ).all()
        for award in awards:
            row = awards_by_program.setdefault(
                award.program_id,
                {
                    "awards": 0,
                    "active_awards": 0,
                    "committed": ZERO,
                    "commitment_unknown": False,
                },
            )
            row["awards"] += 1
            if award.status == "ACTIVE":
                row["active_awards"] += 1
                active_award_ids.add(award.id)
                commitment = _award_commitment(award)
                if commitment is None:
                    row["commitment_unknown"] = True
                else:
                    row["committed"] += commitment

    applied_by_program = {}
    if active_award_ids:
        applied_rows = db.session.execute(
            select(
                FeeAdjustment.scholarship_award_id,
                func.coalesce(func.sum(FeeAdjustment.amount), 0),
            )
            .where(
                FeeAdjustment.scholarship_award_id.in_(active_award_ids),
                FeeAdjustment.kind == "SCHOLARSHIP",
                FeeAdjustment.status == "ACTIVE",
            )
            .group_by(FeeAdjustment.scholarship_award_id)
        ).all()
        program_by_award = {
            award.id: award.program_id
            for award in awards
            if award.id in active_award_ids
        }
        for award_id, applied_amount in applied_rows:
            program_id = program_by_award[award_id]
            applied_by_program[program_id] = (
                applied_by_program.get(program_id, ZERO) + applied_amount
            )

    results = []
    total_budget = ZERO
    total_committed = ZERO
    has_unknown_commitment = False
    total_applied = ZERO
    total_remaining = ZERO
    for program in programs:
        award_totals = awards_by_program.get(
            program.id,
            {
                "awards": 0,
                "active_awards": 0,
                "committed": ZERO,
                "commitment_unknown": False,
            },
        )
        budget = program.total_budget_amount
        committed = (
            None
            if award_totals["commitment_unknown"]
            else award_totals["committed"]
        )
        applied = applied_by_program.get(program.id, ZERO)
        remaining = (
            max(budget - committed, ZERO)
            if budget is not None and committed is not None
            else None
        )
        utilization = (
            round(float(committed / budget * 100), 2)
            if (
                budget is not None
                and budget > ZERO
                and committed is not None
            )
            else None
        )
        if budget is not None:
            total_budget += budget
            if remaining is not None:
                total_remaining += remaining
        if committed is None:
            has_unknown_commitment = True
        else:
            total_committed += committed
        total_applied += applied
        results.append(
            {
                "program_id": program.id,
                "code": program.code,
                "name": program.name,
                "award_type": program.award_type,
                "currency_code": currency_code,
                "budget": budget,
                "committed": committed,
                "applied": applied,
                "remaining": remaining,
                "awards_given": award_totals["awards"],
                "active_awards": award_totals["active_awards"],
                "utilization_pct": utilization,
            }
        )

    return {
        "programs": results,
        "summary": {
            "currency_code": currency_code,
            "total_budget": total_budget,
            "total_committed": (
                None if has_unknown_commitment else total_committed
            ),
            "total_applied": total_applied,
            "total_remaining": total_remaining,
            "overall_utilization_pct": (
                round(float(total_committed / total_budget * 100), 2)
                if total_budget > ZERO and not has_unknown_commitment
                else None
            ),
        },
    }
