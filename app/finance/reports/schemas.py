"""Marshmallow request/response schemas for financial reports.

Schemas stay flat (no nested sub-schemas) because report responses are
aggregation outputs, not ORM entities.
"""

from __future__ import annotations

from marshmallow import Schema, ValidationError, fields, validate, validates_schema


# ---------------------------------------------------------------------------
# Shared academic and currency filters
# ---------------------------------------------------------------------------


class ReportScopeQuerySchema(Schema):
    academic_year_id = fields.UUID(allow_none=True)
    semester_id = fields.UUID(allow_none=True)
    department_id = fields.UUID(allow_none=True)
    currency_code = fields.String(
        load_default="INR",
        validate=validate.Regexp(r"^[A-Z]{3}$"),
    )


def _validate_date_range(data):
    from_date = data.get("from_date")
    to_date = data.get("to_date")
    if from_date is not None and to_date is not None and from_date > to_date:
        raise ValidationError({"to_date": ["Must be on or after from_date."]})


class SummaryQueryParamsSchema(ReportScopeQuerySchema):
    from_date = fields.Date(allow_none=True, format="%Y-%m-%d")
    to_date = fields.Date(allow_none=True, format="%Y-%m-%d")
    reference_date = fields.Date(
        allow_none=True,
        load_default=None,
        format="%Y-%m-%d",
    )

    @validates_schema
    def validate_date_range(self, data, **_kwargs):
        del _kwargs
        _validate_date_range(data)


class TrendsQueryParamsSchema(ReportScopeQuerySchema):
    from_date = fields.Date(allow_none=True, format="%Y-%m-%d")
    to_date = fields.Date(allow_none=True, format="%Y-%m-%d")

    @validates_schema
    def validate_date_range(self, data, **_kwargs):
        del _kwargs
        _validate_date_range(data)


class OutstandingBreakdownQueryParamsSchema(ReportScopeQuerySchema):
    page = fields.Integer(load_default=1, validate=validate.Range(min=1))
    per_page = fields.Integer(
        load_default=20,
        validate=validate.Range(min=1, max=100),
    )
    min_overdue_days = fields.Integer(
        load_default=0,
        validate=validate.Range(min=0),
    )


class CollectionEfficiencyQueryParamsSchema(ReportScopeQuerySchema):
    reference_date = fields.Date(
        allow_none=True,
        load_default=None,
        format="%Y-%m-%d",
    )


class ScholarshipUtilizationQueryParamsSchema(ReportScopeQuerySchema):
    pass


# ---------------------------------------------------------------------------
# KPI snapshot helpers
# ---------------------------------------------------------------------------


class MoneyField(fields.Decimal):
    """Monetary value emitted as string with two decimals; never prints NaN."""

    def __init__(self, *args, **kwargs):
        kwargs.setdefault("as_string", True)
        kwargs.setdefault("places", 2)
        kwargs.setdefault("allow_nan", False)
        kwargs.setdefault("load_default", None)
        kwargs.setdefault("dump_default", None)
        super().__init__(*args, **kwargs)


class DepartmentBreakdownSchema(Schema):
    id = fields.UUID(dump_only=True)
    name = fields.String(dump_only=True)
    invoice_count = fields.Int(dump_only=True)
    invoice_total = MoneyField(dump_only=True)
    total_paid = MoneyField(dump_only=True)
    outstanding = MoneyField(dump_only=True)


# ---------------------------------------------------------------------------
# GET /finance/reports/summary
# ---------------------------------------------------------------------------


class FinanceReportSummaryFiltersSchema(Schema):
    academic_year_id = fields.String(allow_none=True, dump_only=True)
    semester_id = fields.UUID(allow_none=True, dump_only=True)
    department_id = fields.UUID(allow_none=True, dump_only=True)
    from_date = fields.Date(allow_none=True, dump_only=True, format="%Y-%m-%d")
    to_date = fields.Date(allow_none=True, dump_only=True, format="%Y-%m-%d")
    reference_date = fields.Date(
        allow_none=True,
        dump_only=True,
        format="%Y-%m-%d",
    )
    currency_code = fields.String(dump_only=True)


class FinanceReportSummaryKpiSchema(Schema):
    invoices_issued = fields.Int(dump_only=True)
    invoice_total_gross = MoneyField(dump_only=True)
    invoice_total_paid = MoneyField(dump_only=True)
    invoice_outstanding = MoneyField(dump_only=True)
    late_fees_charged = MoneyField(dump_only=True)
    late_fees_collected = MoneyField(dump_only=True)
    scholarship_awards_active = fields.Int(dump_only=True)
    scholarship_total_committed = MoneyField(
        allow_none=True,
        dump_only=True,
    )
    scholarship_total_applied = MoneyField(dump_only=True)
    adjustments_granted_count = fields.Int(dump_only=True)
    adjustments_granted_total = MoneyField(dump_only=True)
    overdue_invoice_count = fields.Int(dump_only=True)
    collection_rate_pct = fields.Float(dump_only=True)


class SummaryResponseSchema(Schema):
    generated_at = fields.DateTime(dump_only=True)
    filters = fields.Nested(FinanceReportSummaryFiltersSchema, dump_only=True)
    kpis = fields.Nested(FinanceReportSummaryKpiSchema, dump_only=True)
    by_department = fields.List(fields.Nested(DepartmentBreakdownSchema), dump_only=True)


# ---------------------------------------------------------------------------
# GET /finance/reports/trends
# ---------------------------------------------------------------------------


class TrendRowSchema(Schema):
    month = fields.String(dump_only=True)
    invoices_issued = fields.Int(dump_only=True)
    invoice_total_gross = MoneyField(dump_only=True)
    invoice_total_paid = MoneyField(dump_only=True)
    invoice_outstanding = MoneyField(dump_only=True)
    late_fees_charged = MoneyField(dump_only=True)
    scholarship_committed = MoneyField(
        allow_none=True,
        dump_only=True,
    )


class TrendsResponseSchema(Schema):
    currency_code = fields.String(dump_only=True)
    series = fields.List(fields.Nested(TrendRowSchema), dump_only=True, data_key="trends")
    csv_blob = fields.String(dump_only=True)


# ---------------------------------------------------------------------------
# GET /finance/reports/outstanding-breakdown
# ---------------------------------------------------------------------------


class OutstandingItemSchema(Schema):
    student_id = fields.UUID(dump_only=True)
    first_name = fields.String(dump_only=True)
    last_name = fields.String(dump_only=True)
    department = fields.String(dump_only=True)
    currency_code = fields.String(dump_only=True)
    total_due = MoneyField(dump_only=True)
    sample_invoice_id = fields.UUID(allow_none=True, dump_only=True)
    overdue_days = fields.Int(dump_only=True)


class OutstandingPaginationSchema(Schema):
    page = fields.Int(dump_only=True)
    per_page = fields.Int(dump_only=True)
    total_records = fields.Int(dump_only=True)
    total_pages = fields.Int(dump_only=True)
    has_next = fields.Bool(dump_only=True)
    has_previous = fields.Bool(dump_only=True)


class OutstandingBreakdownResponseSchema(Schema):
    items = fields.List(fields.Nested(OutstandingItemSchema), dump_only=True)
    pagination = fields.Nested(OutstandingPaginationSchema, dump_only=True)


# ---------------------------------------------------------------------------
# GET /finance/reports/collection-efficiency
# ---------------------------------------------------------------------------


class AgingBucketSchema(Schema):
    bucket = fields.String(dump_only=True)
    label = fields.String(dump_only=True)
    invoice_count = fields.Int(dump_only=True)
    outstanding = MoneyField(dump_only=True)


class CollectionEfficiencyResponseSchema(Schema):
    as_of_date = fields.Date(dump_only=True, format="%Y-%m-%d")
    currency_code = fields.String(dump_only=True)
    buckets = fields.List(fields.Nested(AgingBucketSchema), dump_only=True)
    total_outstanding = MoneyField(dump_only=True)


# ---------------------------------------------------------------------------
# GET /finance/reports/scholarship-utilization
# ---------------------------------------------------------------------------


class ScholarshipProgramSchema(Schema):
    program_id = fields.UUID(dump_only=True)
    code = fields.String(dump_only=True)
    name = fields.String(dump_only=True)
    award_type = fields.String(dump_only=True)
    currency_code = fields.String(dump_only=True)
    budget = MoneyField(allow_none=True, dump_only=True)
    committed = MoneyField(allow_none=True, dump_only=True)
    applied = MoneyField(dump_only=True)
    remaining = MoneyField(allow_none=True, dump_only=True)
    awards_given = fields.Int(dump_only=True)
    active_awards = fields.Int(dump_only=True)
    utilization_pct = fields.Float(allow_none=True, dump_only=True)


class ScholarshipUtilizationSummarySchema(Schema):
    currency_code = fields.String(dump_only=True)
    total_budget = MoneyField(dump_only=True)
    total_committed = MoneyField(allow_none=True, dump_only=True)
    total_applied = MoneyField(dump_only=True)
    total_remaining = MoneyField(dump_only=True)
    overall_utilization_pct = fields.Float(allow_none=True, dump_only=True)


class ScholarshipUtilizationResponseSchema(Schema):
    programs = fields.List(fields.Nested(ScholarshipProgramSchema), dump_only=True)
    summary = fields.Nested(ScholarshipUtilizationSummarySchema, dump_only=True)
