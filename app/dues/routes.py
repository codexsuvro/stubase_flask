from flask.views import MethodView
from flask_jwt_extended import get_jwt_identity
from flask_smorest import Blueprint, abort

from app.auth.permissions import role_required
from app.dues import service
from app.dues.schemas import (
    DueSummaryQuerySchema,
    DueSummaryResponseSchema,
    LateFeeApplySchema,
    LateFeePaginatedResponseSchema,
    LateFeePolicyCreateSchema,
    LateFeePolicyPaginatedResponseSchema,
    LateFeePolicyQuerySchema,
    LateFeePolicyResponseSchema,
    LateFeePolicyUpdateSchema,
    LateFeeQuerySchema,
    LateFeeResponseSchema,
    LateFeeVoidSchema,
    MyDueSummaryResponseSchema,
    StudentDueStatementResponseSchema,
)
from app.dues.service import DuesModuleError


blp = Blueprint(
    "Dues & Late Fees",
    __name__,
    url_prefix="/finance/dues",
    description="Late-fee policy and due-status tracking.",
)


def _run(operation, *args, **kwargs):
    try:
        return operation(*args, **kwargs)
    except DuesModuleError as exc:
        abort(exc.status_code, message=str(exc))


@blp.route("/late-fee-policies")
class LateFeePolicyCollectionResource(MethodView):
    @blp.doc(
        summary="Create a late-fee policy draft",
        description=(
            "Creates a DRAFT late-fee policy for a department, academic year, "
            "and semester. Exactly one amount source (flat or percent) must be "
            "supplied. ADMIN only."
        ),
        security=[{"bearerAuth": []}],
    )
    @blp.arguments(LateFeePolicyCreateSchema)
    @blp.response(201, LateFeePolicyResponseSchema)
    @role_required("ADMIN")
    def post(self, data):
        return _run(
            service.create_late_fee_policy,
            data,
            get_jwt_identity(),
        )

    @blp.doc(
        summary="List late-fee policies",
        description="Returns paginated late-fee policies with optional scope filters. ADMIN only.",
        security=[{"bearerAuth": []}],
    )
    @blp.arguments(LateFeePolicyQuerySchema, location="query")
    @blp.response(200, LateFeePolicyPaginatedResponseSchema)
    @role_required("ADMIN")
    def get(self, query):
        return _run(
            service.get_late_fee_policies,
            page=query["page"],
            per_page=query["per_page"],
            department_id=query.get("department_id"),
            academic_year_id=query.get("academic_year_id"),
            semester_id=query.get("semester_id"),
            status=query.get("status"),
        )


@blp.route("/late-fee-policies/<uuid:policy_id>")
class LateFeePolicyDetailResource(MethodView):
    @blp.doc(
        summary="Get a late-fee policy",
        description="Returns a late-fee policy. ADMIN only.",
        security=[{"bearerAuth": []}],
    )
    @blp.response(200, LateFeePolicyResponseSchema)
    @role_required("ADMIN")
    def get(self, policy_id):
        return _run(service.get_late_fee_policy, policy_id)

    @blp.doc(
        summary="Update a late-fee policy draft",
        description=(
            "Only DRAFT policies may be edited. Providing a late-fee type "
            "recomputes which amount fields are required. ADMIN only."
        ),
        security=[{"bearerAuth": []}],
    )
    @blp.arguments(LateFeePolicyUpdateSchema)
    @blp.response(200, LateFeePolicyResponseSchema)
    @role_required("ADMIN")
    def patch(self, data, policy_id):
        return _run(
            service.update_late_fee_policy,
            policy_id,
            data,
            get_jwt_identity(),
        )


@blp.route("/late-fee-policies/<uuid:policy_id>/activate")
class LateFeePolicyActivateResource(MethodView):
    @blp.doc(
        summary="Activate a late-fee policy",
        description=(
            "Activates a draft policy. Only one active policy per department, "
            "academic year, and semester may exist at a time. ADMIN only."
        ),
        security=[{"bearerAuth": []}],
    )
    @blp.response(200, LateFeePolicyResponseSchema)
    @role_required("ADMIN")
    def post(self, policy_id):
        return _run(
            service.activate_late_fee_policy,
            policy_id,
            get_jwt_identity(),
        )


@blp.route("/late-fee-policies/<uuid:policy_id>/archive")
class LateFeePolicyArchiveResource(MethodView):
    @blp.doc(
        summary="Archive a late-fee policy",
        description=(
            "Archives a draft or active policy without deleting its history. "
            "Idempotent. ADMIN only."
        ),
        security=[{"bearerAuth": []}],
    )
    @blp.response(200, LateFeePolicyResponseSchema)
    @role_required("ADMIN")
    def post(self, policy_id):
        return _run(
            service.archive_late_fee_policy,
            policy_id,
            get_jwt_identity(),
        )


@blp.route("/invoices/<uuid:invoice_id>/late-fees")
class LateFeeCollectionResource(MethodView):
    @blp.doc(
        summary="Apply a late fee to an invoice",
        description=(
            "Computes a late fee from the invoice's outstanding balance using "
            "the active policy for the student's scope, then records an "
            "immutable late-fee row and issues a separate LTF- prefixed "
            "invoice with its PDF. ADMIN only."
        ),
        security=[{"bearerAuth": []}],
    )
    @blp.arguments(LateFeeApplySchema)
    @blp.response(201, LateFeeResponseSchema)
    @role_required("ADMIN")
    def post(self, data, invoice_id):
        return _run(
            service.apply_late_fee,
            invoice_id,
            data,
            get_jwt_identity(),
        )

    @blp.doc(
        summary="List late fees for an invoice",
        description="Returns the late fees applied to one invoice. ADMIN only.",
        security=[{"bearerAuth": []}],
    )
    @blp.arguments(LateFeeQuerySchema, location="query")
    @blp.response(200, LateFeePaginatedResponseSchema)
    @role_required("ADMIN")
    def get(self, query, invoice_id):
        return _run(
            service.get_late_fees,
            page=query["page"],
            per_page=query["per_page"],
            invoice_id=invoice_id,
            status=query.get("status"),
        )


@blp.route("/late-fees")
class LateFeeListResource(MethodView):
    @blp.doc(
        summary="List late fees",
        description="Returns paginated late fees with optional filters. ADMIN only.",
        security=[{"bearerAuth": []}],
    )
    @blp.arguments(LateFeeQuerySchema, location="query")
    @blp.response(200, LateFeePaginatedResponseSchema)
    @role_required("ADMIN")
    def get(self, query):
        return _run(
            service.get_late_fees,
            page=query["page"],
            per_page=query["per_page"],
            invoice_id=query.get("invoice_id"),
            student_id=query.get("student_id"),
            status=query.get("status"),
        )


@blp.route("/late-fees/<uuid:late_fee_id>/void")
class LateFeeVoidResource(MethodView):
    @blp.doc(
        summary="Void a late fee",
        description=(
            "Voids a late fee and its issued invoice while retaining the audit "
            "record. A late fee with recorded payments cannot be voided. "
            "ADMIN only."
        ),
        security=[{"bearerAuth": []}],
    )
    @blp.arguments(LateFeeVoidSchema)
    @blp.response(200, LateFeeResponseSchema)
    @role_required("ADMIN")
    def post(self, data, late_fee_id):
        return _run(
            service.void_late_fee,
            late_fee_id,
            get_jwt_identity(),
            data["reason"],
        )


@blp.route("/students/<uuid:student_id>")
class StudentDueStatementResource(MethodView):
    @blp.doc(
        summary="Get a student's due statement",
        description=(
            "Returns the student's open charges, outstanding invoices, active "
            "late fees, and a grand total. ADMIN only."
        ),
        security=[{"bearerAuth": []}],
    )
    @blp.response(200, StudentDueStatementResponseSchema)
    @role_required("ADMIN")
    def get(self, student_id):
        return _run(service.get_student_due_statement, student_id)


@blp.route("/summary")
class DueSummaryResource(MethodView):
    @blp.doc(
        summary="Get the administrative due summary",
        description=(
            "Aggregates outstanding balances across ISSUED invoices, split "
            "into overdue and open buckets, with optional scope filters. "
            "ADMIN only."
        ),
        security=[{"bearerAuth": []}],
    )
    @blp.arguments(DueSummaryQuerySchema, location="query")
    @blp.response(200, DueSummaryResponseSchema)
    @role_required("ADMIN")
    def get(self, query):
        return _run(
            service.get_due_summary,
            department_id=query.get("department_id"),
            academic_year_id=query.get("academic_year_id"),
            semester_id=query.get("semester_id"),
            status=query.get("status"),
        )


@blp.route("/me")
class MyDueSummaryResource(MethodView):
    @blp.doc(
        summary="Get the authenticated student's due summary",
        description="Students may view only their own due statement.",
        security=[{"bearerAuth": []}],
    )
    @blp.response(200, MyDueSummaryResponseSchema)
    @role_required("STUDENT")
    def get(self):
        return _run(service.get_my_due_summary, get_jwt_identity())
