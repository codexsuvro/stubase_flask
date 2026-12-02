"""Business logic for financial reports.

All public functions accept only user-supplied filter kwargs and call
pure-ORM repo functions. No HTTP plumbing lives here.
"""

from __future__ import annotations

from datetime import date as _date

from app.finance.reports import repository as repo


def get_summary(
    *,
    academic_year_id=None,
    semester_id=None,
    department_id=None,
    currency_code="INR",
    from_date: _date | None = None,
    to_date: _date | None = None,
    reference_date: _date | None = None,
):
    return repo.get_summary(
        academic_year_id=academic_year_id,
        semester_id=semester_id,
        department_id=department_id,
        currency_code=currency_code,
        from_date=from_date,
        to_date=to_date,
        reference_date=reference_date,
    )


def get_trends(
    *,
    academic_year_id=None,
    semester_id=None,
    department_id=None,
    currency_code="INR",
    from_date: _date | None = None,
    to_date: _date | None = None,
):
    return repo.get_trends(
        academic_year_id=academic_year_id,
        semester_id=semester_id,
        department_id=department_id,
        currency_code=currency_code,
        from_date=from_date,
        to_date=to_date,
    )


def get_collection_efficiency(
    *,
    academic_year_id=None,
    semester_id=None,
    department_id=None,
    currency_code="INR",
    reference_date: _date | None = None,
):
    return repo.get_collection_efficiency(
        academic_year_id=academic_year_id,
        semester_id=semester_id,
        department_id=department_id,
        currency_code=currency_code,
        reference_date=reference_date,
    )


def get_outstanding_breakdown(
    *,
    page: int = 1,
    per_page: int = 20,
    academic_year_id=None,
    semester_id=None,
    department_id=None,
    currency_code="INR",
    min_overdue_days: int = 0,
):
    return repo.get_outstanding_breakdown(
        page=page,
        per_page=per_page,
        academic_year_id=academic_year_id,
        semester_id=semester_id,
        department_id=department_id,
        currency_code=currency_code,
        min_overdue_days=min_overdue_days,
    )


def get_scholarship_utilization(
    *,
    academic_year_id=None,
    semester_id=None,
    department_id=None,
    currency_code="INR",
):
    return repo.get_scholarship_utilization(
        academic_year_id=academic_year_id,
        semester_id=semester_id,
        department_id=department_id,
        currency_code=currency_code,
    )
