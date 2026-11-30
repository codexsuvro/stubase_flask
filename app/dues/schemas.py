from decimal import Decimal, InvalidOperation

from marshmallow import (
    Schema,
    ValidationError,
    fields,
    pre_load,
    validate,
    validates,
    validates_schema,
)

from app.finance.schemas import (
    FeeChargeResponseSchema,
    FeeInvoiceResponseSchema,
)


LATE_FEE_POLICY_STATUSES = ("DRAFT", "ACTIVE", "ARCHIVED")
LATE_FEE_TYPES = ("FLAT", "PERCENT")
LATE_FEE_STATUSES = ("ACTIVE", "VOID")


def _reject_over_precision(errors, key, value, exponent_limit):
    del errors
    try:
        number = Decimal(str(value))
    except (InvalidOperation, TypeError, ValueError):
        return
    if not number.is_finite():
        raise ValidationError({key: [f"{key} must be finite."]})
    if number.normalize().as_tuple().exponent < exponent_limit:
        raise ValidationError(
            {key: [f"{key} supports at most {-exponent_limit} decimals."]}
        )


class LateFeePolicyCreateSchema(Schema):
    department_id = fields.UUID(required=True)
    academic_year_id = fields.UUID(required=True)
    semester_id = fields.UUID(required=True)
    grace_days = fields.Integer(load_default=0, validate=validate.Range(min=0))
    late_fee_type = fields.String(
        required=True,
        validate=validate.OneOf(LATE_FEE_TYPES),
    )
    flat_amount = fields.Decimal(
        as_string=True,
        places=2,
        allow_nan=False,
        validate=validate.Range(min=Decimal("0.01")),
    )
    percent = fields.Decimal(
        as_string=True,
        places=4,
        allow_nan=False,
        validate=validate.Range(min=Decimal("0.01"), max=Decimal("100")),
    )
    max_late_fee = fields.Decimal(
        as_string=True,
        places=2,
        allow_nan=False,
        validate=validate.Range(min=Decimal("0.01")),
    )

    @validates_schema
    def validate_amount_source(self, data, **_kwargs):
        del _kwargs
        fee_type = data.get("late_fee_type")
        if fee_type == "FLAT" and data.get("flat_amount") is None:
            raise ValidationError({"flat_amount": ["A FLAT policy requires flat_amount."]})
        if fee_type == "PERCENT" and data.get("percent") is None:
            raise ValidationError({"percent": ["A PERCENT policy requires percent."]})

    @pre_load
    def _guard_amount_precision(self, data, **_kwargs):
        del _kwargs
        if not isinstance(data, dict):
            return data
        _reject_over_precision(None, "flat_amount", data.get("flat_amount"), -2)
        _reject_over_precision(None, "percent", data.get("percent"), -4)
        _reject_over_precision(None, "max_late_fee", data.get("max_late_fee"), -2)
        return data


class LateFeePolicyUpdateSchema(Schema):
    grace_days = fields.Integer(validate=validate.Range(min=0))
    late_fee_type = fields.String(validate=validate.OneOf(LATE_FEE_TYPES))
    flat_amount = fields.Decimal(
        as_string=True,
        allow_none=True,
        places=2,
        allow_nan=False,
        validate=validate.Range(min=Decimal("0.01")),
    )
    percent = fields.Decimal(
        as_string=True,
        allow_none=True,
        places=4,
        allow_nan=False,
        validate=validate.Range(min=Decimal("0.01"), max=Decimal("100")),
    )
    max_late_fee = fields.Decimal(
        as_string=True,
        allow_none=True,
        places=2,
        allow_nan=False,
        validate=validate.Range(min=Decimal("0.01")),
    )

    @validates_schema
    def validate_update(self, data, **_kwargs):
        del _kwargs
        if not data:
            raise ValidationError("At least one field must be provided.")

    @pre_load
    def _guard_amount_precision(self, data, **_kwargs):
        del _kwargs
        if not isinstance(data, dict):
            return data
        _reject_over_precision(None, "flat_amount", data.get("flat_amount"), -2)
        _reject_over_precision(None, "percent", data.get("percent"), -4)
        _reject_over_precision(None, "max_late_fee", data.get("max_late_fee"), -2)
        return data


class LateFeePolicyQuerySchema(Schema):
    page = fields.Integer(
        load_default=1,
        validate=validate.Range(min=1),
    )
    per_page = fields.Integer(
        load_default=20,
        validate=validate.Range(min=1, max=100),
    )
    department_id = fields.UUID()
    academic_year_id = fields.UUID()
    semester_id = fields.UUID()
    status = fields.String(
        validate=validate.OneOf(LATE_FEE_POLICY_STATUSES),
    )


class LateFeePolicyResponseSchema(Schema):
    id = fields.UUID(dump_only=True)
    department_id = fields.UUID(dump_only=True)
    academic_year_id = fields.UUID(dump_only=True)
    semester_id = fields.UUID(dump_only=True)
    grace_days = fields.Integer(dump_only=True)
    late_fee_type = fields.String(dump_only=True)
    flat_amount = fields.Decimal(as_string=True, allow_none=True, dump_only=True)
    percent = fields.Decimal(as_string=True, allow_none=True, dump_only=True)
    max_late_fee = fields.Decimal(
        as_string=True,
        allow_none=True,
        dump_only=True,
    )
    status = fields.String(dump_only=True)
    activated_at = fields.DateTime(allow_none=True, dump_only=True)
    archived_at = fields.DateTime(allow_none=True, dump_only=True)
    created_at = fields.DateTime(dump_only=True)
    updated_at = fields.DateTime(dump_only=True)


class LateFeePolicyPaginationSchema(Schema):
    page = fields.Integer(dump_only=True)
    per_page = fields.Integer(dump_only=True)
    total_records = fields.Integer(dump_only=True)
    total_pages = fields.Integer(dump_only=True)
    has_next = fields.Boolean(dump_only=True)
    has_previous = fields.Boolean(dump_only=True)


class LateFeePolicyPaginatedResponseSchema(Schema):
    items = fields.List(
        fields.Nested(LateFeePolicyResponseSchema),
        dump_only=True,
    )
    pagination = fields.Nested(
        LateFeePolicyPaginationSchema,
        dump_only=True,
    )


class LateFeeApplySchema(Schema):
    reason = fields.String(
        required=True,
        validate=validate.Length(min=1, max=500),
    )

    @validates("reason")
    def validate_reason(self, value, **_kwargs):
        del _kwargs
        if not value.strip():
            raise ValidationError("Reason cannot contain only whitespace.")


class LateFeeVoidSchema(Schema):
    reason = fields.String(
        required=True,
        validate=validate.Length(min=1, max=500),
    )

    @validates("reason")
    def validate_reason(self, value, **_kwargs):
        del _kwargs
        if not value.strip():
            raise ValidationError("Reason cannot contain only whitespace.")


class LateFeeQuerySchema(Schema):
    page = fields.Integer(
        load_default=1,
        validate=validate.Range(min=1),
    )
    per_page = fields.Integer(
        load_default=20,
        validate=validate.Range(min=1, max=100),
    )
    invoice_id = fields.UUID()
    student_id = fields.UUID()
    status = fields.String(validate=validate.OneOf(LATE_FEE_STATUSES))


class LateFeeResponseSchema(Schema):
    id = fields.UUID(dump_only=True)
    invoice_id = fields.UUID(dump_only=True)
    student_id = fields.UUID(dump_only=True)
    policy_id = fields.UUID(dump_only=True)
    grace_days = fields.Integer(dump_only=True)
    late_fee_type = fields.String(dump_only=True)
    flat_amount = fields.Decimal(as_string=True, allow_none=True, dump_only=True)
    percent = fields.Decimal(as_string=True, allow_none=True, dump_only=True)
    max_late_fee = fields.Decimal(
        as_string=True,
        allow_none=True,
        dump_only=True,
    )
    base_amount = fields.Decimal(as_string=True, dump_only=True)
    computed_amount = fields.Decimal(as_string=True, dump_only=True)
    reason = fields.String(dump_only=True)
    status = fields.String(dump_only=True)
    late_fee_invoice_id = fields.UUID(allow_none=True, dump_only=True)
    applied_at = fields.DateTime(dump_only=True)
    applied_by = fields.UUID(dump_only=True)
    voided_at = fields.DateTime(allow_none=True, dump_only=True)
    voided_by = fields.UUID(allow_none=True, dump_only=True)
    void_reason = fields.String(allow_none=True, dump_only=True)
    late_fee_invoice = fields.Nested(
        FeeInvoiceResponseSchema,
        allow_none=True,
        dump_only=True,
    )
    created_at = fields.DateTime(dump_only=True)
    updated_at = fields.DateTime(dump_only=True)


class LateFeePaginatedResponseSchema(Schema):
    items = fields.List(
        fields.Nested(LateFeeResponseSchema),
        dump_only=True,
    )
    pagination = fields.Nested(
        LateFeePolicyPaginationSchema,
        dump_only=True,
    )


class StudentDueStatementResponseSchema(Schema):
    student_id = fields.UUID(dump_only=True)
    uninvoiced_charge_count = fields.Integer(dump_only=True)
    open_charge_balance = fields.Decimal(as_string=True, dump_only=True)
    outstanding_invoice_count = fields.Integer(dump_only=True)
    invoiced_outstanding = fields.Decimal(as_string=True, dump_only=True)
    active_late_fee_count = fields.Integer(dump_only=True)
    grand_total_due = fields.Decimal(as_string=True, dump_only=True)
    charges = fields.List(
        fields.Nested(FeeChargeResponseSchema),
        dump_only=True,
    )
    invoices = fields.List(
        fields.Nested(FeeInvoiceResponseSchema),
        dump_only=True,
    )
    late_fees = fields.List(
        fields.Nested(LateFeeResponseSchema),
        dump_only=True,
    )


class DueSummaryQuerySchema(Schema):
    department_id = fields.UUID()
    academic_year_id = fields.UUID()
    semester_id = fields.UUID()
    status = fields.String(validate=validate.OneOf(("OPEN", "OVERDUE")))


class DueSummaryInvoiceSchema(Schema):
    invoice = fields.Nested(FeeInvoiceResponseSchema, dump_only=True)
    outstanding = fields.Decimal(as_string=True, dump_only=True)
    is_overdue = fields.Boolean(dump_only=True)


class DueSummaryTotalsSchema(Schema):
    overdue_count = fields.Integer(dump_only=True)
    open_count = fields.Integer(dump_only=True)
    overdue_amount = fields.Decimal(as_string=True, dump_only=True)
    open_amount = fields.Decimal(as_string=True, dump_only=True)
    total_outstanding = fields.Decimal(as_string=True, dump_only=True)


class DueSummaryResponseSchema(Schema):
    invoices = fields.List(
        fields.Nested(DueSummaryInvoiceSchema),
        dump_only=True,
    )
    totals = fields.Nested(DueSummaryTotalsSchema, dump_only=True)
    filters = fields.Dict(dump_only=True)


class MyDueSummaryResponseSchema(Schema):
    student_id = fields.UUID(dump_only=True)
    uninvoiced_charge_count = fields.Integer(dump_only=True)
    open_charge_balance = fields.Decimal(as_string=True, dump_only=True)
    outstanding_invoice_count = fields.Integer(dump_only=True)
    invoiced_outstanding = fields.Decimal(as_string=True, dump_only=True)
    active_late_fee_count = fields.Integer(dump_only=True)
    grand_total_due = fields.Decimal(as_string=True, dump_only=True)
    charges = fields.List(
        fields.Nested(FeeChargeResponseSchema),
        dump_only=True,
    )
    invoices = fields.List(
        fields.Nested(FeeInvoiceResponseSchema),
        dump_only=True,
    )
    late_fees = fields.List(
        fields.Nested(LateFeeResponseSchema),
        dump_only=True,
    )
