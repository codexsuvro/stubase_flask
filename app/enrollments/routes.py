from flask.views import MethodView
from flask_smorest import Blueprint, abort
from flask_jwt_extended import get_jwt_identity
from app.auth.permissions import role_required
from app.enrollments.schemas import (
    EnrollmentCreateSchema,
    EnrollmentResponseSchema,
    EnrollmentStatusUpdateSchema,
    EnrollmentStatusHistoryResponseSchema,
    EnrollmentQuerySchema,
    EnrollmentPaginatedResponseSchema,
)
from app.enrollments.repository import (
    get_enrollment_by_id,
    list_enrollments_by_student,
    list_enrollments_paginated,
)
from app.enrollments.service import (
    create_enrollment,
    StudentNotFoundError,
    EnrollmentNotFoundError,
    InvalidEnrollmentError,
    DuplicateEnrollmentError,
    OfferingNotFoundError,
    get_enrollment_status_history,
    update_enrollment_status,
)
from app.models.student import Student
from app.extensions import db


blp = Blueprint(
    "Enrollments",
    __name__,
    url_prefix="/enrollments",
    description="Student course enrollment management.",
)


@blp.route("")
class EnrollmentCollectionResource(MethodView):

    @blp.doc(
        summary="Enroll a student in a course",
        description=(
            "ADMIN only. Creates an enrollment in an OPEN course offering "
            "after validating department, academic state, duplicates and capacity."
        ),
        security=[{"bearerAuth": []}],
    )
    @blp.arguments(EnrollmentCreateSchema)
    @blp.response(201, EnrollmentResponseSchema)
    @role_required("ADMIN")
    def post(self, data):
        try:
            return create_enrollment(
                data,
                actor_user_id=get_jwt_identity(),
            )

        except StudentNotFoundError as exc:
            abort(404, message=str(exc))

        except DuplicateEnrollmentError as exc:
            abort(409, message=str(exc))

        except InvalidEnrollmentError as exc:
            abort(409, message=str(exc))
            
        except OfferingNotFoundError as exc:
            abort(404, message=str(exc))


    @blp.doc(
        summary="List all enrollments",
        description=(
            "ADMIN only. Returns paginated student course enrollments. "
            "Supports filtering by student, course, academic year, "
            "semester and enrollment status."
        ),
        security=[{"bearerAuth": []}],
    )
    @blp.arguments(EnrollmentQuerySchema, location="query")
    @blp.response(200, EnrollmentPaginatedResponseSchema)
    @role_required("ADMIN")
    def get(self, query_args):
        return list_enrollments_paginated(
            page=query_args["page"],
            per_page=query_args["per_page"],
            student_id=query_args.get("student_id"),
            course_id=query_args.get("course_id"),
            academic_year=query_args.get("academic_year"),
            semester=query_args.get("semester"),
            status=query_args.get("status"),
            offering_id=query_args.get("offering_id"),
        )


@blp.route("/<uuid:enrollment_id>")
class EnrollmentDetailResource(MethodView):

    @blp.doc(
        summary="Get enrollment by UUID",
        description="ADMIN only. Returns one enrollment record.",
        security=[{"bearerAuth": []}],
    )
    @blp.response(200, EnrollmentResponseSchema)
    @role_required("ADMIN")
    def get(self, enrollment_id):
        enrollment = get_enrollment_by_id(enrollment_id)

        if enrollment is None:
            abort(404, message="Enrollment not found.")

        return enrollment


@blp.route("/<uuid:enrollment_id>/history")
class EnrollmentStatusHistoryResource(MethodView):
    @blp.doc(
        summary="Get enrollment status history",
        description=(
            "ADMIN only. Returns recorded status events in effective-time "
            "order. Legacy enrollments are not backfilled; history_complete "
            "is false when the original enrollment event is unknown."
        ),
        security=[{"bearerAuth": []}],
    )
    @blp.response(200, EnrollmentStatusHistoryResponseSchema)
    @role_required("ADMIN")
    def get(self, enrollment_id):
        try:
            return get_enrollment_status_history(enrollment_id)
        except EnrollmentNotFoundError as exc:
            abort(404, message=str(exc))


@blp.route("/<uuid:enrollment_id>/status")
class EnrollmentStatusResource(MethodView):
    @blp.doc(
        summary="Change enrollment status",
        description=(
            "ADMIN only. Records a timestamped, reasoned status transition. "
            "COMPLETED is terminal; WITHDRAWN can be reinstated only when "
            "its offering is open, active, and has capacity."
        ),
        security=[{"bearerAuth": []}],
    )
    @blp.arguments(EnrollmentStatusUpdateSchema)
    @blp.response(200, EnrollmentStatusHistoryResponseSchema)
    @role_required("ADMIN")
    def patch(self, data, enrollment_id):
        try:
            return update_enrollment_status(
                enrollment_id=enrollment_id,
                new_status=data["status"],
                reason=data["reason"],
                actor_user_id=get_jwt_identity(),
            )
        except EnrollmentNotFoundError as exc:
            abort(404, message=str(exc))
        except InvalidEnrollmentError as exc:
            abort(409, message=str(exc))


@blp.route("/student/<uuid:student_id>")
class StudentEnrollmentResource(MethodView):

    @blp.doc(
        summary="List enrollments for a student",
        description=(
            "ADMIN only. Returns all enrollments belonging "
            "to the specified Student profile UUID."
        ),
        security=[{"bearerAuth": []}],
    )
    @blp.response(200, EnrollmentResponseSchema(many=True))
    @role_required("ADMIN")
    def get(self, student_id):
        student = db.session.get(Student, student_id)

        if student is None:
            abort(404, message="Student not found.")

        return list_enrollments_by_student(student_id)